"""
tests/test_github_routes.py
────────────────────────────
Unit tests for the GitHub connector API endpoints.

Strategy:
  • Use FastAPI's TestClient (HTTPX under the hood) – no live server needed.
  • Mock ConnectorService so we test the route layer in isolation.
  • Mock get_db dependency to avoid a real MySQL connection.
  • Tests cover: happy path, connector errors, auth errors, DB query.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch

from app.main import app
from app.models.database import get_db
from app.utils.exceptions import AuthenticationError, ConnectorError


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    """Return a TestClient with the real app, but DB dependency overridden."""
    mock_db = MagicMock()
    app.dependency_overrides[get_db] = lambda: mock_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── POST /api/v1/github/sync ──────────────────────────────────────────────────

class TestGitHubSync:

    def test_sync_success(self, client):
        """Happy path: connector returns a valid result."""
        mock_result = {
            "connector": "GitHub",
            "records_stored": 5,
            "elapsed_seconds": 0.42,
        }
        with patch(
            "app.routes.github_routes._service.sync_github",
            return_value=mock_result,
        ):
            resp = client.post(
                "/api/v1/github/sync",
                json={"username": "torvalds", "per_page": 5},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["connector"] == "GitHub"
        assert data["records_stored"] == 5
        assert "elapsed_seconds" in data

    def test_sync_authentication_error(self, client):
        """Should return 401 when the connector raises AuthenticationError."""
        with patch(
            "app.routes.github_routes._service.sync_github",
            side_effect=AuthenticationError("GitHub", "Invalid token"),
        ):
            resp = client.post(
                "/api/v1/github/sync",
                json={"username": "torvalds", "per_page": 5},
            )

        assert resp.status_code == 401
        assert "Invalid token" in resp.json()["detail"]

    def test_sync_connector_error(self, client):
        """Should return 502 on a ConnectorError (upstream API down)."""
        with patch(
            "app.routes.github_routes._service.sync_github",
            side_effect=ConnectorError("GitHub", "Timeout"),
        ):
            resp = client.post(
                "/api/v1/github/sync",
                json={"username": "torvalds", "per_page": 5},
            )

        assert resp.status_code == 502

    def test_sync_invalid_per_page(self, client):
        """Pydantic should reject per_page > 100."""
        resp = client.post(
            "/api/v1/github/sync",
            json={"username": "torvalds", "per_page": 999},
        )
        assert resp.status_code == 422  # Validation error

    def test_sync_default_username(self, client):
        """Omitting username should default to 'torvalds'."""
        mock_result = {"connector": "GitHub", "records_stored": 10, "elapsed_seconds": 0.1}
        with patch(
            "app.routes.github_routes._service.sync_github",
            return_value=mock_result,
        ) as mock_sync:
            client.post("/api/v1/github/sync", json={})

        mock_sync.assert_called_once_with(username="torvalds", per_page=10)


# ── GET /api/v1/github/repos ──────────────────────────────────────────────────

class TestGitHubListRepos:

    def test_list_repos_empty(self, client):
        """Should return empty list when no repos are stored."""
        with patch(
            "app.routes.github_routes.ConnectorService.list_github_repos",
            return_value=[],
        ):
            resp = client.get("/api/v1/github/repos")

        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_repos_with_owner_filter(self, client):
        """Owner query param should be forwarded to the service."""
        with patch(
            "app.routes.github_routes.ConnectorService.list_github_repos",
            return_value=[],
        ) as mock_list:
            client.get("/api/v1/github/repos?owner=torvalds&limit=5")

        call_kwargs = mock_list.call_args
        assert call_kwargs.kwargs.get("owner") == "torvalds"
        assert call_kwargs.kwargs.get("limit") == 5

    def test_list_repos_limit_too_large(self, client):
        """limit > 200 should be rejected by Pydantic."""
        resp = client.get("/api/v1/github/repos?limit=9999")
        assert resp.status_code == 422
