import asyncio
import base64
import json

import pytest

from finn_mcp import finn

LOCATION_FILTER = {
    "display_name": "Område",
    "name": "location",
    "filter_items": [
        {
            "display_name": "Vestland",
            "name": "location",
            "value": "0.22046",
            "hits": 100,
            "filter_items": [
                {
                    "display_name": "Bergen",
                    "name": "location",
                    "value": "1.22046.20220",
                    "hits": 40,
                    "filter_items": [
                        {
                            "display_name": "Årstad",
                            "name": "location",
                            "value": "2.22046.20220.22001",
                            "hits": 5,
                            "filter_items": [],
                        }
                    ],
                }
            ],
        },
        {
            "display_name": "Troms",
            "name": "location",
            "value": "0.20019",
            "hits": 10,
            "filter_items": [
                {
                    "display_name": "Tromsø",
                    "name": "location",
                    "value": "1.20019.20413",
                    "hits": 3,
                    "filter_items": [],
                }
            ],
        },
    ],
}


def search_html(docs, metadata=None, filters=None):
    data = {"docs": docs, "metadata": metadata or {}}
    if filters is not None:
        data["filters"] = filters
    payload = {
        "queries": [
            {
                "queryKey": [{"scope": "search"}],
                "state": {"data": data},
            }
        ]
    }
    encoded = base64.b64encode(json.dumps(payload).encode()).decode()
    return f"<html><body><script>{encoded}</script></body></html>"


TORGET_DOC = {
    "id": 123,
    "heading": "Test jakke",
    "price": {"amount": 500, "currency_code": "NOK"},
    "location": "Oslo",
    "canonical_url": "https://www.finn.no/recommerce/forsale/item/123",
    "image": {"url": "https://img.example/1.jpg"},
    "labels": [{"text": "Som ny"}],
    "trade_type": "Til salgs",
}

CAR_DOC = {
    "ad_id": 456,
    "heading": "Tesla Model 3",
    "location": "Bergen",
    "price": {"amount": 300000, "currency_code": "NOK"},
    "year": 2022,
    "make": "Tesla",
    "model": "Model 3",
    "mileage": 42000,
    "mileage_unit": "km",
    "fuel": "Elektrisk",
    "transmission": "Automat",
    "registration_class": {"value": "Personbil"},
    "image": {"url": "https://img.example/car.jpg"},
}

TORGET_ITEM_HTML = """
<html><body>
  <h1 data-testid="object-title">Test jakke</h1>
  <div class="h2">500 kr</div>
  <div data-testid="description"><div class="whitespace-pre-wrap">Fin jakke</div></div>
  <div data-testid="object-address">Oslo</div>
  <img alt="profilbilde" src="x.jpg"><span>Kari Nordmann</span>
  <section aria-label="Nøkkelinfo">
    <span><p>Tilstand: <b>Som ny</b></p></span>
    <span><p>Merke: <b>Rossignol</b></p></span>
  </section>
  <img data-testid="image-1" srcset="a.jpg 100w, b.jpg 800w">
  <img data-testid="image-2" srcset="a.jpg 100w, b.jpg 800w">
</body></html>
"""

CAR_ITEM_HTML = """
<html><body>
  <script type="application/ld+json">
    {"@type": "Product", "name": "Tesla Model 3", "brand": {"name": "Tesla"},
     "model": "Model 3", "offers": {"price": 300000, "priceCurrency": "NOK"},
     "image": ["https://img.example/car.jpg"]}
  </script>
  <dl><dt>År</dt><dd>2022</dd><dt>Kilometer</dt><dd>42 000 km</dd></dl>
  <div data-testid="description"><div class="whitespace-pre-wrap">God bil</div></div>
  <div data-testid="object-address">Bergen</div>
</body></html>
"""


def test_parse_torget_search():
    html = search_html(
        [TORGET_DOC],
        {"result_size": {"match_count": 42}, "paging": {"current": 2, "last": 5}},
    )
    results = finn.parse_torget_search(html)
    assert results == [
        {
            "finn_code": "123",
            "title": "Test jakke",
            "price": "500 NOK",
            "location": "Oslo",
            "url": "https://www.finn.no/recommerce/forsale/item/123",
            "trade_type": "Til salgs",
            "image": "https://img.example/1.jpg",
            "labels": ["Som ny"],
        }
    ]
    paging = finn.parse_paging(finn.extract_search_data(html))
    assert paging == {"total_results": 42, "page": 2, "total_pages": 5}


def test_parse_car_search():
    results = finn.parse_car_search(search_html([CAR_DOC]))
    assert len(results) == 1
    car = results[0]
    assert car["finn_code"] == "456"
    assert car["make"] == "Tesla"
    assert car["mileage"] == "42000 km"
    assert car["registration_class"] == "Personbil"
    assert car["url"] == "https://www.finn.no/mobility/item/456"


def test_parse_search_rejects_unknown_html():
    with pytest.raises(finn.FinnError, match="Cannot parse"):
        finn.parse_torget_search("<html></html>")
    with pytest.raises(finn.FinnError, match="Cannot parse"):
        finn.parse_car_search("<html></html>")


def test_parse_torget_item():
    item = finn.parse_torget_item(TORGET_ITEM_HTML)
    assert item["title"] == "Test jakke"
    assert item["price"] == "500 kr"
    assert item["description"] == "Fin jakke"
    assert item["seller"] == "Kari Nordmann"
    assert item["key_info"] == {"Tilstand": "Som ny", "Merke": "Rossignol"}
    assert item["images"] == ["b.jpg"]


def test_parse_torget_item_inside_template():
    html = (
        "<html><body><template>"
        '<h1 data-testid="object-title">I template</h1><div class="h2">150 kr</div>'
        "</template></body></html>"
    )
    item = finn.parse_torget_item(html)
    assert item["title"] == "I template"
    assert item["price"] == "150 kr"


def test_parse_car_item():
    item = finn.parse_car_item(CAR_ITEM_HTML)
    assert item["name"] == "Tesla Model 3"
    assert item["price"] == "300000 NOK"
    assert item["specs"] == {"År": "2022", "Kilometer": "42 000 km"}
    assert item["description"] == "God bil"
    assert item["location"] == "Bergen"


def test_search_torget_builds_url(monkeypatch):
    seen = {}

    async def fake_fetch(url):
        seen["url"] = url
        return search_html([TORGET_DOC], {"result_size": {"match_count": 1}})

    monkeypatch.setattr(finn, "fetch_html", fake_fetch)
    data = asyncio.run(
        finn.search_torget(query="jakke", price_to=1500, condition=["2", "3"], shipping=True)
    )
    assert data["results_on_page"] == 1
    assert data["total_results"] == 1
    assert "recommerce/forsale/search?q=jakke" in seen["url"]
    assert "price_to=1500" in seen["url"]
    assert "condition=2&condition=3" in seen["url"]
    assert "shipping_types=0" in seen["url"]


def test_search_cars_builds_url(monkeypatch):
    seen = {}

    async def fake_fetch(url):
        seen["url"] = url
        return search_html([CAR_DOC])

    monkeypatch.setattr(finn, "fetch_html", fake_fetch)
    data = asyncio.run(finn.search_cars(fuel="Elektrisk", price_to=300000, year_from=2020))
    assert data["results"][0]["make"] == "Tesla"
    assert "mobility/search/car?" in seen["url"]
    assert "fuel=Elektrisk" in seen["url"]
    assert "price_to=300000" in seen["url"]


def test_parse_locations_flattens_tree():
    html = search_html([TORGET_DOC], filters=[LOCATION_FILTER])
    assert finn.parse_locations(html) == [
        {"name": "Vestland", "path": "Vestland", "code": "0.22046", "hits": 100},
        {"name": "Bergen", "path": "Vestland > Bergen", "code": "1.22046.20220", "hits": 40},
        {
            "name": "Årstad",
            "path": "Vestland > Bergen > Årstad",
            "code": "2.22046.20220.22001",
            "hits": 5,
        },
        {"name": "Troms", "path": "Troms", "code": "0.20019", "hits": 10},
        {"name": "Tromsø", "path": "Troms > Tromsø", "code": "1.20019.20413", "hits": 3},
    ]


def test_parse_locations_query_folds_diacritics():
    html = search_html([TORGET_DOC], filters=[LOCATION_FILTER])
    names = [loc["name"] for loc in finn.parse_locations(html, "tromso")]
    assert names == ["Tromsø"]
    names = [loc["name"] for loc in finn.parse_locations(html, "BERGEN")]
    assert names == ["Bergen", "Årstad"]


def test_parse_locations_missing_filter_rejected():
    with pytest.raises(finn.FinnError, match="location filter"):
        finn.parse_locations(search_html([TORGET_DOC]))


def test_search_torget_location_names_and_codes(monkeypatch):
    seen = {}

    async def fake_fetch(url):
        seen["url"] = url
        return search_html([TORGET_DOC])

    monkeypatch.setattr(finn, "fetch_html", fake_fetch)
    asyncio.run(finn.search_torget(location=["Oslo", "0.22042", "Bergen"]))
    assert "location=0.20061&location=0.22042&location=1.22046.20220" in seen["url"]

    asyncio.run(finn.search_torget(location="vestland, tromso"))
    assert "location=0.22046&location=1.20019.20413" in seen["url"]


def test_search_unknown_location_name_rejected():
    with pytest.raises(ValueError, match="Unknown location name"):
        asyncio.run(finn.search_torget(location="Nowhereby"))
    with pytest.raises(ValueError, match="Unknown location name"):
        asyncio.run(finn.search_cars(location=["Oslo", "Nowhereby"]))


def test_search_cars_location_and_radius(monkeypatch):
    seen = {}

    async def fake_fetch(url):
        seen["url"] = url
        return search_html([CAR_DOC])

    monkeypatch.setattr(finn, "fetch_html", fake_fetch)
    asyncio.run(finn.search_cars(location="Bergen", lat=60.39, lon=5.32, radius=10000))
    assert "location=1.22046.20220" in seen["url"]
    assert "lat=60.39" in seen["url"]
    assert "lon=5.32" in seen["url"]
    assert "radius=10000" in seen["url"]


def test_list_locations_fetches_torget_search(monkeypatch):
    seen = {}

    async def fake_fetch(url):
        seen["url"] = url
        return search_html([TORGET_DOC], filters=[LOCATION_FILTER])

    monkeypatch.setattr(finn, "fetch_html", fake_fetch)
    locations = asyncio.run(finn.list_locations("bergen"))
    assert seen["url"] == "https://www.finn.no/recommerce/forsale/search"
    assert [loc["code"] for loc in locations] == ["1.22046.20220", "2.22046.20220.22001"]


def test_invalid_finn_code_rejected():
    with pytest.raises(ValueError, match="Invalid FINN-kode"):
        asyncio.run(finn.get_torget_item("abc/../123"))
    with pytest.raises(ValueError, match="Invalid FINN-kode"):
        asyncio.run(finn.get_car_item(""))
