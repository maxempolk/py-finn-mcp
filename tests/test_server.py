import asyncio

from finn_mcp.server import mcp


def test_tools_registered():
    tools = asyncio.run(mcp.list_tools())
    assert {tool.name for tool in tools} == {
        "search_finn_torget",
        "get_finn_torget_item",
        "search_finn_cars",
        "get_finn_car_item",
    }


def test_search_tool_schema_has_query():
    tools = asyncio.run(mcp.list_tools())
    torget = next(t for t in tools if t.name == "search_finn_torget")
    assert "query" in torget.input_schema["properties"]
    assert "price_to" in torget.input_schema["properties"]
