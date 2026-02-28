# SaaS Data Connector

A production-grade, Hevo-style data pipeline built with **FastAPI**, **SQLAlchemy**, and **MySQL**.

![Python](https://img.shields.io/badge/Python-3.10-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-green)
![MySQL](https://img.shields.io/badge/MySQL-8.0-orange)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.30-red)

---

## What is this?

This project simulates a real SaaS data connector (like Hevo, Fivetran, or Airbyte).
It fetches data from external APIs, transforms it, and stores it in a MySQL database.
```
Fetch → Transform → Store
```

---

## Features

- ✅ REST API using FastAPI
- ✅ GitHub API connector (fetch repositories)
- ✅ OpenWeather API connector (fetch weather data)
- ✅ MySQL database storage using SQLAlchemy ORM
- ✅ Retry mechanism for failed API calls
- ✅ Structured logging with rotating file handler
- ✅ OOP design with Abstract Base Class
- ✅ Pydantic validation for requests and responses
- ✅ Unit tests with pytest
- ✅ Interactive API docs (Swagger UI)

---

## Project Structure
```
saas_connector/
├── app/
│   ├── connectors/
│   │   ├── base_connector.py      ← Abstract base class
│   │   ├── github_connector.py    ← GitHub API connector
│   │   └── weather_connector.py   ← OpenWeather connector
│   ├── models/
│   │   ├── database.py            ← SQLAlchemy engine + session
│   │   └── orm_models.py          ← Database table models
│   ├── routes/
│   │   ├── github_routes.py       ← GitHub API endpoints
│   │   ├── weather_routes.py      ← Weather API endpoints
│   │   └── health_routes.py       ← Health check endpoint
│   ├── services/
│   │   ├── connector_service.py   ← Business logic layer
│   │   └── schemas.py             ← Pydantic schemas
│   ├── utils/
│   │   ├── logger.py              ← Logging setup
│   │   └── exceptions.py          ← Custom exceptions
│   └── main.py                    ← FastAPI app factory
├── config/
│   └── settings.py                ← Environment configuration
├── tests/
│   ├── test_connectors.py         ← Connector unit tests
│   └── test_github_routes.py      ← Route unit tests
├── logs/                          ← Auto-generated log files
├── .env.example                   ← Environment variables template
├── requirements.txt               ← Python dependencies
└── run.py                         ← Server entry point
```

---

## Tech Stack

| Technology | Purpose |
|---|---|
| FastAPI | REST API framework |
| SQLAlchemy | ORM and database management |
| MySQL | Database |
| PyMySQL | MySQL driver |
| Pydantic | Data validation |
| Tenacity | Retry mechanism |
| Pytest | Unit testing |
| Uvicorn | ASGI server |

---

## Getting Started

### Prerequisites
- Python 3.10
- MySQL 8.0

### Installation
```bash
# Clone the repository
git clone https://github.com/your-username/saas-connector.git
cd saas-connector

# Create virtual environment
py -3.10 -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
```

### Configure .env
```env
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=saas_connector
GITHUB_TOKEN=ghp_your_token_here
OPENWEATHER_API_KEY=your_openweather_key_here
```

### Create Database
```sql
CREATE DATABASE saas_connector;
```

### Run the Server
```bash
python run.py
```

Open your browser at **http://localhost:8000/docs**

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/v1/github/sync` | Sync GitHub repositories |
| GET | `/api/v1/github/repos` | List stored repositories |
| POST | `/api/v1/weather/sync` | Sync weather data |
| GET | `/api/v1/weather/records` | List stored weather records |

---

## Example Usage

### Sync GitHub Repositories
```bash
curl -X POST http://localhost:8000/api/v1/github/sync \
  -H "Content-Type: application/json" \
  -d '{"username": "torvalds", "per_page": 5}'
```

Response:
```json
{
  "connector": "GitHub",
  "records_stored": 5,
  "elapsed_seconds": 1.23,
  "message": "Sync completed successfully."
}
```

### Sync Weather Data
```bash
curl -X POST http://localhost:8000/api/v1/weather/sync \
  -H "Content-Type: application/json" \
  -d '{"city": "London"}'
```

Response:
```json
{
  "connector": "OpenWeather",
  "records_stored": 1,
  "elapsed_seconds": 0.45,
  "message": "Sync completed successfully."
}
```

---

## OOP Design

### Abstract Base Class (Template Method Pattern)
```
BaseConnector (ABC)
├── fetch()      → Get raw data from API
├── transform()  → Convert to ORM models
├── store()      → Save to MySQL
└── sync()       → Orchestrates fetch→transform→store
```

### Inheritance
```
BaseConnector
├── GitHubConnector
└── WeatherConnector
```

---

## Running Tests
```bash
pytest
```

---

## Get API Keys

- **GitHub Token** → https://github.com/settings/tokens
- **OpenWeather Key** → https://openweathermap.org/api

---

## Author

Your Name — [@your-github-mrlazy004](https://github.com/mrlazy004)
