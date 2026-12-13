import asyncio
import base64
import json

import pytest

from finn_mcp import finn


def search_html(docs, metadata=None):
    payload = {
        "queries": [
            {
                "queryKey": [{"scope": "search"}],
                "state": {"data": {"docs": docs, "metadata": metadata or {}}},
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


def test_invalid_finn_code_rejected():
    with pytest.raises(ValueError, match="Invalid FINN-kode"):
        asyncio.run(finn.get_torget_item("abc/../123"))
    with pytest.raises(ValueError, match="Invalid FINN-kode"):
        asyncio.run(finn.get_car_item(""))
