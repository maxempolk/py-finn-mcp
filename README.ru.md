# finn-mcp (Python)

[English version](README.md)

Неофициальный [MCP](https://modelcontextprotocol.io/)-сервер для
норвежского маркетплейса [FINN.no](https://www.finn.no/): только
**Torget** (б/у товары) и **автомобили (bil)**.

Порт идеи проекта [viktorfa/finn_mcp](https://github.com/viktorfa/finn_mcp)
(Node.js) на Python; лодки, holiday homes и Klarna Price Guide не портируются.

## Инструменты

| Инструмент | Что делает |
|---|---|
| `search_finn_torget` | Поиск на Torget: запрос, категория, цена, состояние, цвет, размер, локация/радиус, сортировка, пагинация |
| `get_finn_torget_item` | Детали объявления Torget по FINN-kode |
| `search_finn_cars` | Поиск автомобилей: запрос, цена, год, пробег, топливо, кузов, коробка, привод, продавец, локация/радиус |
| `get_finn_car_item` | Детали автомобиля по FINN-kode: характеристики (specs), описание, фото, цена |
| `list_finn_locations` | Коды локаций FINN (регион > город > район) с числом объявлений |

Фильтр `location` в обоих поисках принимает название региона/города
(`"Oslo"`, `"Vestland"`, `"Bergen"`), код FINN (`"0.20061"`) или несколько
значений (список или строка через запятую, семантика OR). Названия вне
встроенного списка регионов и крупных городов разрешаются через
`list_finn_locations`; поиск по радиусу — через `lat`/`lon`/`radius`.

Поиски возвращают `search_url`, `total_results`, `page`, `total_pages`
(`null`, если FINN их не отдал), `results_on_page` и `results`.
Нераспознанная страница поиска — ошибка, а не пустой результат.

## Установка

Нужны Python ≥ 3.12 и [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Подключение к MCP-клиенту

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

Замените `/path/to/finn-mcp` на локальный путь к репозиторию. Сервер
работает по транспорту stdio.

## Использование без MCP

Те же функции доступны как обычный Python API (`finn_mcp.finn`):
`search_torget(...)`, `get_torget_item(...)`, `search_cars(...)`,
`get_car_item(...)`, `list_locations(...)` — все async.

## Разработка

```bash
uv run pytest        # тесты (без сети: парсинг на синтетических фикстурах)
uv run ruff check .
uv run ruff format .
```

Структура: `src/finn_mcp/finn.py` — запросы и парсинг, `src/finn_mcp/server.py` — MCP-инструменты.

## Дисклеймер

Неофициальный проект. FINN.no не аффилирован с ним. Уважайте условия
использования FINN.no, не делайте лишних запросов.

Лицензия: MIT.
