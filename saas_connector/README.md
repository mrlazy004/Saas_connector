# SaaS Data Connector

A production-grade, Hevo-style data pipeline built with **FastAPI**, **SQLAlchemy**, and **MySQL**. It fetches data from the GitHub and OpenWeather APIs, transforms it, and stores it in a relational database.

```
┌─────────────────────────────────────────────────────────────┐
│                     Data Pipeline                           │
│                                                             │
│  External API  →  Fetch  →  Transform  →  Store  →  MySQL  │
│  (GitHub /          │           │            │              │
│  OpenWeather)   connector   ORM models    session           │
└─────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
saas_connector/
├── app/
│   ├── connectors/          # API connectors (OOP layer)
│   │   ├── base_connector.py    ← Abstract base class
│   │   ├── github_connector.py  ← GitHub implementation
│   │   └── weather_connector.py ← OpenWeather implementation
│   ├── models/              # SQLAlchemy ORM + DB session
│   │   ├── database.py
│   │   └── orm_models.py
│   ├── routes/              # FastAPI routers (thin handlers)
│   │   ├── github_routes.py
│   │   ├── weather_routes.py
│   │   └── health_routes.py
│   ├── services/            # Business logic + Pydantic schemas
│   │   ├── connector_service.py
│   │   └── schemas.py
│   ├── utils/               # Cross-cutting concerns
│   │   ├── logger.py
│   │   └── exceptions.py
│   └── main.py              # FastAPI app factory
├── config/
│   └── settings.py          # Pydantic-settings config
├── tests/
│   ├── test_github_routes.py
│   ├── test_weather_routes.py
│   └── test_connectors.py
├── logs/                    # Auto-created at runtime
├── .env.example
├── requirements.txt
└── run.py
```

---

## Quick Start

### 1. Clone and install

```bash
git clone <repo-url>
cd saas_connector
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your DB credentials, GitHub token, OpenWeather key
```

### 3. Create the database

```sql
CREATE DATABASE saas_connector CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Run the server

```bash
python run.py
# OR for production:
# uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### 5. Run tests

```bash
pytest
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/api/v1/github/sync` | Fetch → Transform → Store GitHub repos |
| GET | `/api/v1/github/repos` | List stored GitHub repos |
| POST | `/api/v1/weather/sync` | Fetch → Transform → Store weather data |
| GET | `/api/v1/weather/records` | List stored weather records |

Interactive docs: **http://localhost:8000/docs**

### Example: Sync GitHub repos

```bash
curl -X POST http://localhost:8000/api/v1/github/sync \
  -H "Content-Type: application/json" \
  -d '{"username": "torvalds", "per_page": 10}'
```

Response:
```json
{
  "connector": "GitHub",
  "records_stored": 10,
  "elapsed_seconds": 1.234,
  "message": "Sync completed successfully."
}
```

### Example: Sync weather

```bash
curl -X POST http://localhost:8000/api/v1/weather/sync \
  -H "Content-Type: application/json" \
  -d '{"city": "Bengaluru"}'
```

---

## OOP Design Explained

### 1. Abstract Base Class (ABC) + Template Method Pattern

`BaseConnector` defines the **contract** every connector must follow:

```python
class BaseConnector(ABC):
    @abstractmethod
    def fetch(self, **kwargs) -> Any: ...      # Step 1
    @abstractmethod
    def transform(self, raw) -> list: ...      # Step 2
    @abstractmethod
    def store(self, records) -> int: ...       # Step 3

    def sync(self, **kwargs) -> dict:          # Orchestrates 1→2→3
        raw = self.fetch(**kwargs)
        records = self.transform(raw)
        count = self.store(records)
        return {...}
```

`GitHubConnector` and `WeatherConnector` **extend** BaseConnector and only override the three abstract methods. The `sync()` orchestration is inherited unchanged – a textbook Template Method pattern.

### 2. Polymorphism

Both connectors are called identically by the service layer:

```python
github_connector.sync(username="torvalds")
weather_connector.sync(city="London")
```

The service doesn't know (or care) which connector it's using.

### 3. Composition in the Service Layer

`ConnectorService` **has a** GitHubConnector and a WeatherConnector (composition). This is preferable to inheriting from them because the service has a different responsibility (orchestration) than the connectors (data fetching).

### 4. Pydantic for Schema Validation

Every request and response is a Pydantic `BaseModel` subclass, giving automatic validation, coercion, and OpenAPI docs.

### 5. Exception Hierarchy

```
SaaSConnectorError
├── ConnectorError (retriable)
│   ├── AuthenticationError (not retriable)
│   └── RateLimitError (not retriable)
└── DataTransformError
```

---

## Retry Mechanism

Retries live in `BaseConnector._make_request()`, powered by **tenacity**:

- `stop_after_attempt(N)` – configured via `CONNECTOR_MAX_RETRIES`
- `wait_fixed(N)` – fixed wait between retries (`CONNECTOR_BACKOFF_WAIT`)
- Only retries on `ConnectorError` (transient failures)
- Does NOT retry `AuthenticationError` or `RateLimitError` (permanent)

---

## Performance Improvements

| Area | Current | Improvement |
|------|---------|-------------|
| HTTP | requests (sync, 1 conn/request) | Use `httpx.AsyncClient` with connection pooling |
| Concurrency | Sequential syncs | `asyncio.gather()` for parallel connector runs |
| DB writes | Row-by-row | Bulk `INSERT` with `session.bulk_save_objects()` |
| Caching | None | Redis cache for repeated fetches within TTL |
| Rate limiting | None | Token bucket / Redis rate limiter per connector |
| Pagination | Single page | Async generator that pages through all results |

---

## Adding Concurrency

### Option A – asyncio (I/O-bound)

```python
# Make fetch() async with httpx
async def fetch(self, **kwargs):
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=self._build_headers())
        return response.json()

# Run multiple connectors in parallel
results = await asyncio.gather(
    github.sync(username="torvalds"),
    weather.sync(city="London"),
    weather.sync(city="New York"),
)
```

### Option B – Celery (distributed task queue)

```python
# tasks.py
@celery.task(bind=True, max_retries=3)
def sync_github_task(self, username, per_page):
    try:
        return GitHubConnector().sync(username=username, per_page=per_page)
    except ConnectorError as exc:
        raise self.retry(exc=exc, countdown=60)
```

This enables scheduled syncs, distributed workers, and task monitoring via Flower.

---

## Authentication

| Connector | Method | Header/Param |
|-----------|--------|--------------|
| GitHub | Bearer token | `Authorization: Bearer <GITHUB_TOKEN>` |
| OpenWeather | API key | `?appid=<OPENWEATHER_API_KEY>` |

Keys are loaded from environment variables via `pydantic-settings` – never hardcoded.
