"""
app/routes/github_routes.py
─────────────────────────────
FastAPI router for GitHub connector endpoints.

Routes:
    POST /github/sync      → trigger Fetch → Transform → Store
    GET  /github/repos     → list stored repositories
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.services.connector_service import ConnectorService
from app.services.schemas import (
    GitHubSyncRequest,
    GitHubRepoResponse,
    SyncResponse,
)
from app.utils.exceptions import AuthenticationError, ConnectorError, DataTransformError
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/github", tags=["GitHub"])

# Singleton service instance (could also be injected via Depends for testability)
_service = ConnectorService()


@router.post("/sync", response_model=SyncResponse, summary="Sync GitHub repositories")
def sync_github(body: GitHubSyncRequest):
    """
    Trigger the GitHub data pipeline:
      1. Fetch repositories for *username* from the GitHub API
      2. Transform raw JSON → ORM models
      3. Upsert records into MySQL

    Returns a summary of the sync operation.
    """
    try:
        result = _service.sync_github(
            username=body.username, per_page=body.per_page
        )
        return SyncResponse(**result)
    except AuthenticationError as exc:
        logger.warning(f"Auth error: {exc}")
        raise HTTPException(status_code=401, detail=str(exc))
    except ConnectorError as exc:
        logger.error(f"Connector error: {exc}")
        raise HTTPException(status_code=502, detail=str(exc))
    except DataTransformError as exc:
        logger.error(f"Transform error: {exc}")
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.exception(f"Unexpected error during GitHub sync: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error.")


@router.get("/repos", response_model=list[GitHubRepoResponse], summary="List stored repos")
def list_repos(
    owner: str | None = Query(default=None, description="Filter by GitHub owner login"),
    limit: int = Query(default=20, ge=1, le=200, description="Max results to return"),
    db: Session = Depends(get_db),
):
    """Return stored GitHub repository records from the database."""
    try:
        repos = ConnectorService.list_github_repos(db, owner=owner, limit=limit)
        return repos
    except Exception as exc:
        logger.exception(f"Error listing GitHub repos: {exc}")
        raise HTTPException(status_code=500, detail="Failed to retrieve repositories.")
