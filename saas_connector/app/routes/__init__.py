from .github_routes import router as github_router
from .weather_routes import router as weather_router
from .health_routes import router as health_router

__all__ = ['github_router', 'weather_router', 'health_router']