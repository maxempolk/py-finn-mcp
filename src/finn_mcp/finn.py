"""Fetching and parsing FINN.no Torget and car (bil) listings.

Ported from https://github.com/viktorfa/finn_mcp (Node.js), trimmed to
Torget + cars only. FINN search pages embed their data as base64-encoded
JSON inside a <script> tag; item pages are plain HTML.
"""

import base64
import json
import re
import urllib.parse
from typing import Any

import httpx2
from bs4 import BeautifulSoup
from bs4.element import NavigableString

try:  # BS4 >= 4.15: FINN template contents parse as TemplateString
    from bs4.element import TemplateString

    _STRING_TYPES = (NavigableString, TemplateString)
except ImportError:  # pragma: no cover
    _STRING_TYPES = (NavigableString,)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
)
BASE = "https://www.finn.no"

# FINN geo hierarchy: 0.<fylke>, 1.<fylke>.<kommune>, 2.<fylke>.<kommune>.<bydel>.
# Curated region/city names -> codes, verified against the `location` facet
# tree in live search payloads. For any other municipality use list_locations().
_LOCATION_NAME_TO_CODE_RAW: dict[str, str] = {
    # Fylker (counties)
    "Agder": "0.22042",
    "Akershus": "0.20003",
    "Buskerud": "0.20007",
    "Finnmark": "0.20020",
    "Innlandet": "0.22034",
    "Møre og Romsdal": "0.20015",
    "Nordland": "0.20018",
    "Oslo": "0.20061",
    "Rogaland": "0.20012",
    "Svalbard": "0.20506",
    "Telemark": "0.20009",
    "Troms": "0.20019",
    "Trøndelag": "0.20016",
    "Vestfold": "0.20008",
    "Vestland": "0.22046",
    "Østfold": "0.20002",
    # Major cities / municipalities
    "Alta": "1.20020.20441",
    "Arendal": "1.22042.20166",
    "Asker": "1.20003.20046",
    "Bergen": "1.22046.20220",
    "Bodø": "1.20018.20367",
    "Bærum": "1.20003.20045",
    "Drammen": "1.20007.20110",
    "Fredrikstad": "1.20002.20024",
    "Halden": "1.20002.20021",
    "Hamar": "1.22034.20063",
    "Hammerfest": "1.20020.20439",
    "Haugesund": "1.20012.20197",
    "Kristiansand": "1.22042.20179",
    "Kristiansund": "1.20015.20281",
    "Larvik": "1.20008.20135",
    "Lillestrøm": "1.20003.22105",
    "Molde": "1.20015.20280",
    "Moss": "1.20002.20022",
    "Narvik": "1.20018.20368",
    "Sandnes": "1.20012.20195",
    "Sarpsborg": "1.20002.20023",
    "Skien": "1.20009.20147",
    "Stavanger": "1.20012.20196",
    "Tromsø": "1.20019.20413",
    "Trondheim": "1.20016.20318",
    "Tønsberg": "1.20008.20133",
    "Vadsø": "1.20020.20438",
    "Ålesund": "1.20015.20282",
}

_LOCATION_CODE_RE = re.compile(r"^[012]\.\d+(\.\d+)*$")


def _normalize_location_name(name: str) -> str:
    folded = name.strip().casefold()
    for src, dst in (("æ", "ae"), ("ø", "o"), ("å", "a")):
        folded = folded.replace(src, dst)
    return " ".join(folded.split())


LOCATION_NAME_TO_CODE: dict[str, str] = {
    _normalize_location_name(name): code for name, code in _LOCATION_NAME_TO_CODE_RAW.items()
}


def _resolve_locations(location: str | list[str] | None) -> list[str]:
    """Resolve names/codes to FINN location codes; repeated params OR together."""
    if location is None:
        return []
    values = location.split(",") if isinstance(location, str) else list(location)
    codes: list[str] = []
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        if _LOCATION_CODE_RE.match(text):
            codes.append(text)
            continue
        code = LOCATION_NAME_TO_CODE.get(_normalize_location_name(text))
        if code is None:
            raise ValueError(
                f"Unknown location name: {value!r}. Use a known region/city name or a "
                "FINN location code (discover codes with list_locations())."
            )
        codes.append(code)
    return codes


class FinnError(RuntimeError):
    """FINN page could not be fetched or parsed."""


# --------------------------------------------------------------------------
# Search payload (base64 JSON in a <script> tag)
# --------------------------------------------------------------------------

_SCRIPT_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)


def extract_search_data(html: str) -> dict[str, Any] | None:
    for match in _SCRIPT_RE.finditer(html):
        content = match.group(1).strip()
        if not content.startswith("ey"):
            continue
        try:
            data = json.loads(base64.b64decode(content).decode("utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or not isinstance(data.get("queries"), list):
            continue
        for query in data["queries"]:
            if not isinstance(query, dict):
                continue
            key = query.get("queryKey") or []
            state = query.get("state") or {}
            if key and isinstance(key[0], dict) and key[0].get("scope") == "search":
                payload = state.get("data")
                if isinstance(payload, dict) and isinstance(payload.get("docs"), list):
                    return payload
    return None


def _count(value: Any, minimum: int = 0) -> int | None:
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value >= minimum
        else None
    )


def parse_paging(data: dict[str, Any]) -> dict[str, int | None]:
    metadata = data.get("metadata") or {}
    return {
        "total_results": _count((metadata.get("result_size") or {}).get("match_count")),
        "page": _count((metadata.get("paging") or {}).get("current"), 1),
        "total_pages": _count((metadata.get("paging") or {}).get("last")),
    }


def _require_search_data(html: str) -> dict[str, Any]:
    data = extract_search_data(html)
    if data is None:
        raise FinnError("Cannot parse FINN search: expected search data is missing or malformed")
    return data


def _price(doc: dict[str, Any]) -> str | None:
    price = doc.get("price")
    if not isinstance(price, dict) or price.get("amount") is None:
        return None
    return f"{price['amount']} {price.get('currency_code') or 'NOK'}"


def parse_torget_search(html: str) -> list[dict[str, Any]]:
    results = []
    for doc in _require_search_data(html)["docs"]:
        finn_code = str(doc.get("id") or doc.get("ad_id") or "")
        result: dict[str, Any] = {
            "finn_code": finn_code,
            "title": doc.get("heading"),
            "price": _price(doc) or "No price listed",
            "location": doc.get("location") or "No location",
            "url": doc.get("canonical_url") or f"{BASE}/recommerce/forsale/item/{finn_code}",
        }
        if doc.get("trade_type"):
            result["trade_type"] = doc["trade_type"]
        image = (doc.get("image") or {}).get("url") if isinstance(doc.get("image"), dict) else None
        if not image and isinstance(doc.get("image_urls"), list) and doc["image_urls"]:
            image = doc["image_urls"][0]
        if image:
            result["image"] = image
        if isinstance(doc.get("labels"), list) and doc["labels"]:
            labels = [label.get("text") for label in doc["labels"] if label.get("text")]
            if labels:
                result["labels"] = labels
        results.append(result)
    return results


def parse_car_search(html: str) -> list[dict[str, Any]]:
    results = []
    for doc in _require_search_data(html)["docs"]:
        finn_code = str(doc.get("ad_id") or doc.get("id") or "")
        result: dict[str, Any] = {
            "finn_code": finn_code,
            "heading": doc.get("heading"),
            "location": doc.get("location"),
            "price": _price(doc),
            "year": doc.get("year"),
            "url": doc.get("canonical_url") or f"{BASE}/mobility/item/{finn_code}",
            "image": (doc.get("image") or {}).get("url")
            if isinstance(doc.get("image"), dict)
            else None,
        }
        for field in ("make", "model", "fuel", "transmission"):
            if doc.get(field):
                result[field] = doc[field]
        if doc.get("mileage") is not None:
            result["mileage"] = f"{doc['mileage']} {doc.get('mileage_unit') or 'km'}"
        reg_class = doc.get("registration_class")
        if reg_class:
            result["registration_class"] = (
                reg_class.get("value") if isinstance(reg_class, dict) else reg_class
            )
        if doc.get("dealer_segment"):
            result["dealer_segment"] = doc["dealer_segment"]
        results.append(result)
    return results


def parse_locations(html: str, query: str | None = None) -> list[dict[str, Any]]:
    """Flatten the `location` facet tree (Område) from a search payload.

    Each entry has name, path (e.g. 'Vestland > Bergen'), code and hits.
    `query` filters case-insensitively by name/path (Norwegian diacritics folded).
    """
    data = _require_search_data(html)
    facet = next(
        (
            item
            for item in data.get("filters") or []
            if isinstance(item, dict) and item.get("name") == "location"
        ),
        None,
    )
    if facet is None:
        raise FinnError("Cannot parse FINN locations: location filter is missing")
    needle = _normalize_location_name(query) if query else ""
    locations: list[dict[str, Any]] = []

    def walk(items: Any, parent_path: str = "") -> None:
        for item in items or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("display_name") or "")
            path = f"{parent_path} > {name}" if parent_path else name
            if not needle or needle in _normalize_location_name(path):
                locations.append(
                    {
                        "name": name,
                        "path": path,
                        "code": item.get("value"),
                        "hits": _count(item.get("hits")),
                    }
                )
            walk(item.get("filter_items"), path)

    walk(facet.get("filter_items"))
    return locations


# --------------------------------------------------------------------------
# Item detail pages (HTML)
# --------------------------------------------------------------------------


def _text(node: Any) -> str:
    return node.get_text(types=_STRING_TYPES).strip() if node is not None else ""


def _parse(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html, "html.parser")
    # FINN puts item content inside <template>, which CSS selectors skip.
    for template in soup.find_all("template"):
        template.unwrap()
    return soup


def _first_text(tree: Any, *selectors: str) -> str:
    for selector in selectors:
        text = _text(tree.select_one(selector))
        if text:
            return text
    return ""


def parse_torget_item(html: str) -> dict[str, Any]:
    tree = _parse(html)

    price = ""
    for node in tree.select(".h2"):
        if re.search(r"\d+\s*kr", _text(node)):
            price = _text(node)
            break

    seller = ""
    img = tree.select_one('img[alt*="profilbilde"]')
    if img is not None:
        seller = _text(img.find_next_sibling())
    if not seller:
        for div in tree.find_all("div"):
            text = _text(div)
            if "Selger:" in text and len(text) < 200:
                seller = text.split("Selger:", 1)[1].strip()
                break

    key_info: dict[str, str] = {}
    for node in tree.select('section[aria-label="Nøkkelinfo"] span p'):
        text = _text(node)
        bold = _text(node.find("b"))
        label = text.replace(bold, "").strip().removesuffix(":").strip() if bold else ""
        if label and bold:
            key_info[label] = bold

    images: list[str] = []
    for node in tree.select('img[data-testid^="image-"]'):
        srcset = node.get("srcset")
        if srcset:
            url = srcset.split(",")[-1].strip().split(" ")[0]
            if url and url not in images:
                images.append(url)

    return {
        "title": _first_text(tree, 'h1[data-testid="object-title"]', "h1"),
        "price": price,
        "description": _first_text(
            tree, '[data-testid="description"] .whitespace-pre-wrap', '[data-testid="description"]'
        ),
        "location": _first_text(tree, '[data-testid="object-address"]'),
        "seller": seller,
        "key_info": key_info,
        "images": images[:8],
    }


def parse_car_item(html: str) -> dict[str, Any]:
    tree = _parse(html)

    product: dict[str, Any] = {
        "name": None,
        "brand": None,
        "model": None,
        "price": None,
        "images": [],
    }
    for node in tree.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(node.get_text())
        except Exception:
            continue
        if isinstance(data, dict) and data.get("@type") == "Product":
            offers = data.get("offers") if isinstance(data.get("offers"), dict) else {}
            image = data.get("image")
            product = {
                "name": data.get("name"),
                "brand": (data.get("brand") or {}).get("name")
                if isinstance(data.get("brand"), dict)
                else None,
                "model": data.get("model"),
                "price": f"{offers['price']} {offers.get('priceCurrency') or 'NOK'}"
                if offers.get("price") is not None
                else None,
                "images": image if isinstance(image, list) else ([image] if image else []),
            }
            break

    specs: dict[str, str] = {}
    label: str | None = None
    for node in tree.select("dt, dd"):
        if node.name == "dt":
            label = _text(node) or None
        elif label:
            specs[label] = _text(node)
            label = None

    return {
        **product,
        "specs": specs,
        "description": _first_text(
            tree, '[data-testid="description"] .whitespace-pre-wrap', '[data-testid="description"]'
        )
        or None,
        "location": _first_text(tree, '[data-testid="object-address"]') or None,
    }


# --------------------------------------------------------------------------
# HTTP + searches
# --------------------------------------------------------------------------


async def fetch_html(url: str) -> str:
    try:
        async with httpx2.AsyncClient(
            timeout=30, follow_redirects=True, headers={"User-Agent": UA}
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text
    except httpx2.HTTPStatusError as exc:
        raise FinnError(f"HTTP error! status: {exc.response.status_code}") from exc
    except httpx2.HTTPError as exc:
        raise FinnError(f"Request failed: {exc}") from exc


def _url(base: str, params: list[tuple[str, str]]) -> str:
    query = urllib.parse.urlencode(params)
    return f"{base}?{query}" if query else base


def _add(params: list[tuple[str, str]], key: str, value: Any) -> None:
    if value is not None:
        params.append((key, str(value)))


def _add_many(params: list[tuple[str, str]], key: str, values: Any) -> None:
    for value in values or []:
        params.append((key, str(value)))


def _check_finn_code(finn_code: str) -> str:
    code = str(finn_code).strip()
    if not code.isdigit():
        raise ValueError(f"Invalid FINN-kode: {finn_code!r}")
    return code


async def search_torget(
    *,
    query: str | None = None,
    page: int | None = None,
    sort: str | None = None,
    category: str | None = None,
    sub_category: str | None = None,
    location: str | list[str] | None = None,
    price_from: int | None = None,
    price_to: int | None = None,
    condition: list[str] | None = None,
    trade_type: str | None = None,
    dealer_segment: list[str] | None = None,
    clothing_size: str | None = None,
    shoe_size: int | None = None,
    colour: list[str] | None = None,
    shipping: bool = False,
    published_today: bool = False,
    lat: float | None = None,
    lon: float | None = None,
    radius: int | None = None,
) -> dict[str, Any]:
    params: list[tuple[str, str]] = []
    _add(params, "q", query)
    if page and page > 1:
        _add(params, "page", page)
    _add(params, "sort", sort)
    _add(params, "category", category)
    _add(params, "sub_category", sub_category)
    _add_many(params, "location", _resolve_locations(location))
    _add(params, "price_from", price_from)
    _add(params, "price_to", price_to)
    _add_many(params, "condition", condition)
    _add(params, "trade_type", trade_type)
    _add_many(params, "dealer_segment", dealer_segment)
    _add(params, "clothing_size", clothing_size)
    _add(params, "shoe_size", shoe_size)
    _add_many(params, "colour", colour)
    if shipping:
        params.append(("shipping_types", "0"))
    if published_today:
        params.append(("published", "1"))
    if lat is not None and lon is not None:
        _add(params, "lat", lat)
        _add(params, "lon", lon)
        _add(params, "radius", radius or 30000)

    url = _url(f"{BASE}/recommerce/forsale/search", params)
    html = await fetch_html(url)
    results = parse_torget_search(html)
    return {
        "search_url": url,
        **parse_paging(_require_search_data(html)),
        "results_on_page": len(results),
        "results": results,
    }


async def search_cars(
    *,
    query: str | None = None,
    page: int | None = None,
    sort: str | None = None,
    price_from: int | None = None,
    price_to: int | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    mileage_from: int | None = None,
    mileage_to: int | None = None,
    fuel: str | None = None,
    body_type: str | None = None,
    transmission: str | None = None,
    wheel_drive: str | None = None,
    dealer_segment: str | None = None,
    location: str | list[str] | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius: int | None = None,
) -> dict[str, Any]:
    params: list[tuple[str, str]] = []
    _add(params, "q", query)
    if page and page > 1:
        _add(params, "page", page)
    _add(params, "sort", sort)
    _add(params, "price_from", price_from)
    _add(params, "price_to", price_to)
    _add(params, "year_from", year_from)
    _add(params, "year_to", year_to)
    _add(params, "mileage_from", mileage_from)
    _add(params, "mileage_to", mileage_to)
    _add(params, "fuel", fuel)
    _add(params, "body_type", body_type)
    _add(params, "transmission", transmission)
    _add(params, "wheel_drive", wheel_drive)
    _add(params, "dealer_segment", dealer_segment)
    _add_many(params, "location", _resolve_locations(location))
    if lat is not None and lon is not None:
        _add(params, "lat", lat)
        _add(params, "lon", lon)
        _add(params, "radius", radius or 30000)

    url = _url(f"{BASE}/mobility/search/car", params)
    html = await fetch_html(url)
    results = parse_car_search(html)
    return {
        "search_url": url,
        **parse_paging(_require_search_data(html)),
        "results_on_page": len(results),
        "results": results,
    }


async def list_locations(query: str | None = None) -> list[dict[str, Any]]:
    """Discover FINN location codes from the filter tree of a Torget search page."""
    html = await fetch_html(f"{BASE}/recommerce/forsale/search")
    return parse_locations(html, query)


async def get_torget_item(finn_code: str) -> dict[str, Any]:
    code = _check_finn_code(finn_code)
    url = f"{BASE}/recommerce/forsale/item/{code}"
    return {"finn_code": code, "url": url, **parse_torget_item(await fetch_html(url))}


async def get_car_item(finn_code: str) -> dict[str, Any]:
    code = _check_finn_code(finn_code)
    url = f"{BASE}/mobility/item/{code}"
    return {"finn_code": code, "url": url, **parse_car_item(await fetch_html(url))}
