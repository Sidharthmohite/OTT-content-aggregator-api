from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.api.search import router as search_router
from src.api.auth import router as auth_router
from src.api.genres import router as genres_router
from src.api.platforms import router as platforms_router
from src.api.titles import router as titles_router
from src.api.movies import router as movies_router
from src.api.web_series import router as web_series_router

app = FastAPI(
    title="OTT Content Aggregator API",
    description="API to explore movies, web series and OTT platforms",
    version="1.0.0",
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


app.include_router(search_router)
app.include_router(titles_router)
app.include_router(auth_router)
app.include_router(genres_router)
app.include_router(platforms_router)
app.include_router(movies_router)
app.include_router(web_series_router)


@app.get("/")
def home():
    return {"message": "Welcome to OTT Content Aggregator API"}


@app.get("/health")
def health():
    return {"status": "healthy"}


# --- Cache invalidation: clear cached search/genre results after any successful write ---
from src.core import cache as _cache

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_CATALOG_PREFIXES = ("/movies", "/web-series", "/titles", "/genres", "/platforms")


@app.middleware("http")
async def invalidate_cache_on_write(request: Request, call_next):
    response = await call_next(request)
    if (
        request.method in _WRITE_METHODS
        and response.status_code < 400
        and request.url.path.startswith(_CATALOG_PREFIXES)
    ):
        _cache.invalidate_prefix("search:", "genre:")
    return response
