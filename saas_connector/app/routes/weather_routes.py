"""
app/routes/weather_routes.py
──────────────────────────────
FastAPI router for OpenWeather connector endpoints.

Routes:
    POST /weather/sync     → trigger Fetch → Transform → Store
    GET  /weather/records  → list stored weather records
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.services.connector_service import ConnectorService
from app.services.schemas import (
    WeatherSyncRequest,
    WeatherRecordResponse,
    SyncResponse,
)
from app.utils.exceptions import AuthenticationError, ConnectorError, DataTransformError
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/weather", tags=["OpenWeather"])

_service = ConnectorService()


@router.post("/sync", response_model=SyncResponse, summary="Sync weather data")
def sync_weather(body: WeatherSyncRequest):
    """
    Trigger the OpenWeather data pipeline:
      1. Fetch current weather for *city*
      2. Transform raw JSON → ORM model
      3. Append record to MySQL (time-series)

    Returns a summary of the sync operation.
    """
    try:
        result = _service.sync_weather(city=body.city)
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
        logger.exception(f"Unexpected error during weather sync: {exc}")
        raise HTTPException(status_code=500, detail="Internal server error.")


@router.get(
    "/records",
    response_model=list[WeatherRecordResponse],
    summary="List stored weather records",
)
def list_weather(
    city: str | None = Query(default=None, description="Filter by city name (partial match)"),
    limit: int = Query(default=20, ge=1, le=200, description="Max results to return"),
    db: Session = Depends(get_db),
):
    """Return stored weather records from the database."""
    try:
        records = ConnectorService.list_weather_records(db, city=city, limit=limit)
        return records
    except Exception as exc:
        logger.exception(f"Error listing weather records: {exc}")
        raise HTTPException(status_code=500, detail="Failed to retrieve weather records.")
