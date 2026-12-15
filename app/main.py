"""Punto de entrada principal de la aplicación FastAPI."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

import app.models  # noqa: F401 - Garantiza que SQLAlchemy registre todas las tablas
from app.api.gym_members import router as gym_members_router
from app.api.parking import router as parking_router
from app.core.database import Base, engine


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    """Crea las tablas en la base de datos automáticamente al iniciar el servidor."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Gym Parking System API",
    description=(
        "Sistema de control de parqueadero con beneficio de 2 horas gratis "
        "para miembros del gimnasio y validación obligatoria en punto de pago."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(parking_router)
app.include_router(gym_members_router)


@app.get("/health", tags=["Sistema"])
def health_check() -> dict[str, str]:
    """Verifica que el servidor esté activo y respondiendo correctamente."""
    return {"status": "ok", "service": "gym-parking-system"}
