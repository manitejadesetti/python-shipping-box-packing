"""FastAPI application entrypoint for the shipping box packing service."""

from fastapi import FastAPI

from app.api.packing import router as packing_router

app = FastAPI(
    title="Shipping Box Packing Service",
    description="REST API for packing packages into fixed-catalogue shipping boxes.",
    version="1.0.0",
)

app.include_router(packing_router)


@app.get("/health", tags=["health"], summary="Health check")
def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
