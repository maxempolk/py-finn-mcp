"""MCP server (stdio) with FINN.no Torget + car tools."""

from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from . import __version__, finn

mcp = MCPServer("finn-mcp", version=__version__)

TorgetSort = Literal[
    "RELEVANCE", "PUBLISHED_DESC", "PUBLISHED_ASC", "PRICE_ASC", "PRICE_DESC", "CLOSEST"
]
CarSort = Literal[
    "RELEVANCE",
    "PUBLISHED_DESC",
    "PRICE_ASC",
    "PRICE_DESC",
    "YEAR_ASC",
    "YEAR_DESC",
    "MILEAGE_ASC",
    "MILEAGE_DESC",
]


@mcp.tool()
async def search_finn_torget(
    query: Annotated[str | None, Field(description="Search query")] = None,
    page: Annotated[int | None, Field(description="Page number")] = None,
    sort: Annotated[TorgetSort | None, Field(description="Sort order")] = None,
    category: Annotated[
        str | None,
        Field(
            description=(
                "Top-level category code: 0.93=Elektronikk, 0.69=Sport/friluft, "
                "0.71=Klær/kosmetikk, 0.78=Møbler/interiør, 0.67=Hage/oppussing, "
                "0.86=Fritid/hobby, 0.68=Foreldre/barn, 0.76=Antikviteter/kunst, "
                "0.77=Dyr/utstyr, 0.91=Næring, 0.90=Bil/båt-utstyr"
            )
        ),
    ] = None,
    sub_category: Annotated[str | None, Field(description="Sub-category code")] = None,
    location: Annotated[
        str | list[str] | None,
        Field(
            description=(
                "Region/city name ('Oslo', 'Vestland', 'Bergen'), FINN location code "
                "('0.20061' for Oslo, '1.22046.20220' for Bergen), or a list/comma-separated "
                "mix (OR). For other municipalities use list_finn_locations to find the code."
            )
        ),
    ] = None,
    price_from: Annotated[int | None, Field(description="Minimum price (NOK)")] = None,
    price_to: Annotated[int | None, Field(description="Maximum price (NOK)")] = None,
    condition: Annotated[
        list[str] | None,
        Field(description="1=Helt ny, 2=Som ny, 3=Pent brukt, 4=Godt brukt, 5=Må fikses"),
    ] = None,
    trade_type: Annotated[
        str | None, Field(description="1=Til salgs, 2=Gis bort, 3=Ønskes kjøpt")
    ] = None,
    dealer_segment: Annotated[
        list[str] | None, Field(description="Seller type: 1=Privat, 3=Forhandler")
    ] = None,
    clothing_size: Annotated[
        str | None, Field(description="Clothing size (XS, S, M, L, XL, ...)")
    ] = None,
    shoe_size: Annotated[int | None, Field(description="Shoe size (EU), e.g. 42")] = None,
    colour: Annotated[
        list[str] | None,
        Field(
            description=(
                "2=Svart, 3=Grå, 4=Hvit, 5=Beige, 6=Gul, 7=Oransje, 8=Rød, "
                "9=Rosa, 10=Blå, 11=Grønn, 12=Brun, 13=Sølv, 14=Gull, 15=Lilla, 1=Flerfarget"
            )
        ),
    ] = None,
    shipping: Annotated[
        bool, Field(description="Only items with Fiks ferdig (integrated shipping)")
    ] = False,
    published_today: Annotated[bool, Field(description="Only items published today")] = False,
    lat: Annotated[float | None, Field(description="Latitude for proximity search")] = None,
    lon: Annotated[float | None, Field(description="Longitude for proximity search")] = None,
    radius: Annotated[
        int | None, Field(description="Radius in meters (default 30000), needs lat/lon")
    ] = None,
) -> dict:
    """Search secondhand items on FINN.no Torget. Returns total_results, page,
    total_pages (null when unavailable), results_on_page and results."""
    return await finn.search_torget(
        query=query,
        page=page,
        sort=sort,
        category=category,
        sub_category=sub_category,
        location=location,
        price_from=price_from,
        price_to=price_to,
        condition=condition,
        trade_type=trade_type,
        dealer_segment=dealer_segment,
        clothing_size=clothing_size,
        shoe_size=shoe_size,
        colour=colour,
        shipping=shipping,
        published_today=published_today,
        lat=lat,
        lon=lon,
        radius=radius,
    )


@mcp.tool()
async def get_finn_torget_item(
    finn_code: Annotated[str, Field(description="The FINN-kode (numeric item ID)")],
) -> dict:
    """Get details of a Torget item by its FINN-kode."""
    return await finn.get_torget_item(finn_code)


@mcp.tool()
async def search_finn_cars(
    query: Annotated[str | None, Field(description="Search query, e.g. 'tesla model 3'")] = None,
    page: Annotated[int | None, Field(description="Page number")] = None,
    sort: Annotated[CarSort | None, Field(description="Sort order")] = None,
    price_from: Annotated[int | None, Field(description="Minimum price (NOK)")] = None,
    price_to: Annotated[int | None, Field(description="Maximum price (NOK)")] = None,
    year_from: Annotated[int | None, Field(description="Minimum model year")] = None,
    year_to: Annotated[int | None, Field(description="Maximum model year")] = None,
    mileage_from: Annotated[int | None, Field(description="Minimum mileage (km)")] = None,
    mileage_to: Annotated[int | None, Field(description="Maximum mileage (km)")] = None,
    fuel: Annotated[
        str | None, Field(description="Fuel type, e.g. 'Elektrisk', 'Diesel', 'Bensin'")
    ] = None,
    body_type: Annotated[
        str | None, Field(description="Body type, e.g. 'SUV', 'Sedan', 'Stasjonsvogn'")
    ] = None,
    transmission: Annotated[str | None, Field(description="'Automat' or 'Manuell'")] = None,
    wheel_drive: Annotated[
        str | None,
        Field(description="'Firehjulsdrift', 'Forhjulsdrift' or 'Bakhjulsdrift'"),
    ] = None,
    dealer_segment: Annotated[str | None, Field(description="'Privat' or 'Forhandler'")] = None,
    location: Annotated[
        str | list[str] | None,
        Field(
            description=(
                "Region/city name ('Oslo', 'Vestland', 'Bergen'), FINN location code "
                "('0.20061' for Oslo, '1.22046.20220' for Bergen), or a list/comma-separated "
                "mix (OR). For other municipalities use list_finn_locations to find the code."
            )
        ),
    ] = None,
    lat: Annotated[float | None, Field(description="Latitude for proximity search")] = None,
    lon: Annotated[float | None, Field(description="Longitude for proximity search")] = None,
    radius: Annotated[
        int | None, Field(description="Radius in meters (default 30000), needs lat/lon")
    ] = None,
) -> dict:
    """Search for cars (bil) on FINN.no. Returns price, year, mileage, make, model, fuel, etc."""
    return await finn.search_cars(
        query=query,
        page=page,
        sort=sort,
        price_from=price_from,
        price_to=price_to,
        year_from=year_from,
        year_to=year_to,
        mileage_from=mileage_from,
        mileage_to=mileage_to,
        fuel=fuel,
        body_type=body_type,
        transmission=transmission,
        wheel_drive=wheel_drive,
        dealer_segment=dealer_segment,
        location=location,
        lat=lat,
        lon=lon,
        radius=radius,
    )


@mcp.tool()
async def list_finn_locations(
    query: Annotated[
        str | None,
        Field(
            description=(
                "Substring matched case-insensitively against region/city names "
                "(e.g. 'bergen', 'vest'); omit to list the full tree"
            )
        ),
    ] = None,
) -> dict:
    """List FINN location codes (fylke > kommune > bydel) with result counts.
    Use to discover the code for a place before filtering torget/car searches."""
    return {"locations": await finn.list_locations(query)}


@mcp.tool()
async def get_finn_car_item(
    finn_code: Annotated[str, Field(description="The FINN-kode (numeric item ID)")],
) -> dict:
    """Get details of a car listing by its FINN-kode: specs, description, images, price."""
    return await finn.get_car_item(finn_code)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
