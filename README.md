# finn-mcp (Python)

[Русская версия](README.ru.md)

Unofficial [MCP](https://modelcontextprotocol.io/) server for the Norwegian
marketplace [FINN.no](https://www.finn.no/): **Torget** (secondhand items)
and **cars (bil)** only.

A Python port of the idea behind [viktorfa/finn_mcp](https://github.com/viktorfa/finn_mcp)
(Node.js); boats, holiday homes, and Klarna Price Guide are not ported.

## Tools

| Tool | What it does |
|---|---|
| `search_finn_torget` | Torget search: query, category, price, condition, colour, size, location/radius, sorting, pagination |
| `get_finn_torget_item` | Torget listing details by FINN-kode |
| `search_finn_cars` | Car search: query, price, year, mileage, fuel, body type, transmission, wheel drive, seller, location/radius |
| `get_finn_car_item` | Car details by FINN-kode: specs, description, images, price |
| `list_finn_locations` | Discover FINN location codes (region > city > district) with result counts |

Location filters (`location` on both searches) accept a region/city name
(`"Oslo"`, `"Vestland"`, `"Bergen"`), a FINN code (`"0.20061"`), or several of
them (list or comma-separated string, OR semantics). Names outside the built-in
region/major-city list can be resolved with `list_finn_locations`; proximity
search works via `lat`/`lon`/`radius` on both searches.

Searches return `search_url`, `total_results`, `page`, `total_pages`
(`null` when FINN does not provide them), `results_on_page`, and `results`.
An unrecognized search page is an error, not an empty result.

## Installation

Requires Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Connecting an MCP client

```json
{
  "mcpServers": {
    "finn-mcp": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/finn-mcp", "finn-mcp"]
    }
  }
}
```

Replace `/path/to/finn-mcp` with the local path to this repository. The
server runs over the stdio transport.

## Usage without MCP

The same functions are available as a plain Python API (`finn_mcp.finn`):
`search_torget(...)`, `get_torget_item(...)`, `search_cars(...)`,
`get_car_item(...)`, `list_locations(...)` — all async.

## Development

```bash
uv run pytest        # tests (offline: parsing against synthetic fixtures)
uv run ruff check .
uv run ruff format .
```

Layout: `src/finn_mcp/finn.py` — requests and parsing, `src/finn_mcp/server.py` — MCP tools.

## Disclaimer

Unofficial project. FINN.no is not affiliated with it. Respect FINN.no's
terms of service and avoid excessive requests.

License: MIT.
