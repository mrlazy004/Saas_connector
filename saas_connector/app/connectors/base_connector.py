"""
app/connectors/base_connector.py
──────────────────────────────────
Abstract Base Connector – the heart of the OOP design.

Design Decisions
────────────────
• BaseConnector is an Abstract Base Class (ABC).  It defines the *contract*
  (interface) that every connector must fulfil without knowing HOW they do it.

• The Template Method Pattern is used here:
    sync() calls  fetch() → transform() → store()
  Subclasses override each step; the orchestration logic lives in ONE place.

• Retry logic (via tenacity) is baked into _make_request() so ALL connectors
  get retries for free – subclasses just call self._make_request(url).

• Authentication is injected via _build_headers() which subclasses override,
  keeping auth logic close to each connector rather than in generic code.

Performance / Concurrency hooks
────────────────────────────────
• _make_request() is intentionally synchronous (requests library) to keep
  the codebase simple for now.  To add concurrency:
    - swap requests for httpx.AsyncClient and make fetch() async
    - run multiple connector.sync() calls with asyncio.gather()
    - or dispatch each sync() to a ThreadPoolExecutor/Celery worker
"""

import time
from abc import ABC, abstractmethod
from typing import Any

import requests
from tenacity import (
    retry,
    stop_after_attempt,
    wait_fixed,
    retry_if_exception_type,
    before_sleep_log,
)

from config.settings import get_settings
from app.utils.logger import get_logger
from app.utils.exceptions import (
    AuthenticationError,
    ConnectorError,
    RateLimitError,
)

logger = get_logger(__name__)
settings = get_settings()


class BaseConnector(ABC):
    """
    Abstract base class for all SaaS data connectors.

    Subclasses MUST implement:
        - _build_headers()  → auth / request headers
        - fetch()           → raw API data
        - transform()       → cleaned, normalised Python objects
        - store()           → persistence to the DB

    Subclasses SHOULD NOT override:
        - sync()            → orchestration (Fetch → Transform → Store)
        - _make_request()   → HTTP + retry logic
    """

    def __init__(self, name: str):
        self.name = name
        self.logger = get_logger(f"connector.{name}")
        self._session = requests.Session()
        self._session.headers.update(self._build_headers())

    # ── Abstract interface ─────────────────────────────────────────────────────

    @abstractmethod
    def _build_headers(self) -> dict[str, str]:
        """Return HTTP headers (including auth) for this connector."""

    @abstractmethod
    def fetch(self, **kwargs) -> Any:
        """Fetch raw JSON from the upstream API."""

    @abstractmethod
    def transform(self, raw_data: Any) -> list[Any]:
        """Transform raw API response into a list of ORM model instances."""

    @abstractmethod
    def store(self, records: list[Any]) -> int:
        """Persist transformed records; return the count stored."""

    # ── Template method (orchestration) ────────────────────────────────────────

    def sync(self, **fetch_kwargs) -> dict[str, Any]:
        """
        Execute the full Fetch → Transform → Store pipeline.

        Returns a summary dict suitable for returning in an API response.
        """
        self.logger.info(f"[{self.name}] Starting sync with params={fetch_kwargs}")
        start = time.perf_counter()

        raw = self.fetch(**fetch_kwargs)
        records = self.transform(raw)
        count = self.store(records)

        elapsed = round(time.perf_counter() - start, 3)
        self.logger.info(
            f"[{self.name}] Sync complete — {count} records stored in {elapsed}s"
        )
        return {"connector": self.name, "records_stored": count, "elapsed_seconds": elapsed}

    # ── Shared HTTP helper with retry ──────────────────────────────────────────

    def _make_request(self, url: str, params: dict | None = None) -> dict:
        """
        GET *url* with automatic retry on transient failures.

        Retry policy (configured via settings):
          - max attempts : settings.connector_max_retries
          - wait between : settings.connector_backoff_wait seconds (fixed)
          - retried on   : ConnectorError (NOT auth/rate-limit errors)
        """
        @retry(
            stop=stop_after_attempt(settings.connector_max_retries),
            wait=wait_fixed(settings.connector_backoff_wait),
            retry=retry_if_exception_type(ConnectorError),
            before_sleep=before_sleep_log(self.logger, logger.level),
            reraise=True,
        )
        def _get() -> dict:
            try:
                response = self._session.get(
                    url, params=params, timeout=settings.connector_timeout
                )
            except requests.exceptions.Timeout:
                raise ConnectorError(self.name, f"Request timed out: {url}")
            except requests.exceptions.ConnectionError as exc:
                raise ConnectorError(self.name, f"Connection error: {exc}")

            if response.status_code == 401:
                raise AuthenticationError(self.name, "Invalid or missing API credentials.")
            if response.status_code == 403:
                raise AuthenticationError(self.name, "Access forbidden — check token scopes.")
            if response.status_code == 429:
                raise RateLimitError(self.name, "Rate limit hit — back off and retry.")
            if not response.ok:
                raise ConnectorError(
                    self.name,
                    f"HTTP {response.status_code} from {url}: {response.text[:200]}",
                )

            return response.json()

        return _get()
