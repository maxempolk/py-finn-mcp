# AGENTS.md

Небольшой проект: неофициальный MCP-сервер FINN.no (Torget + автомобили) на Python.
Намеренно без оверинженеринга — один модуль парсинга/HTTP (`src/finn_mcp/finn.py`)
и один модуль MCP (`src/finn_mcp/server.py`). Не добавляйте слои/абстракции без нужды.

## Команды

```bash
uv sync              # окружение (Python >=3.12, uv)
uv run pytest        # тесты, без сети
uv run ruff check .  # lint
uv run ruff format . # формат
uv run finn-mcp      # MCP-сервер (stdio), вручную обычно не запускают
```

## Правила

- Стек: MCP Python SDK v2 (`MCPServer`), `httpx2`, `beautifulsoup4` (`html.parser`).
- Только Torget (`recommerce/forsale`) и cars (`mobility/search/car`, `mobility/item`).
  Лодки/holiday/Klarna не реализовывать.
- FINN отдаёт поиск как base64-JSON в `<script>`, детали — HTML; селекторы
  сверять с оригиналом `viktorfa/finn_mcp`, если FINN поменял вёрстку.
- Тесты — только синтетические фикстуры в `tests/`, без сети и больших дампов страниц.
- Уважайте ToS FINN.no: без лишних запросов и агрессивного парсинга.
