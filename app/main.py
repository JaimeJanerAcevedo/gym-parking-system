"""Punto de entrada principal de la aplicación FastAPI."""

from fastapi import FastAPI

app = FastAPI(
    title="Gym Parking System API",
    description=(
        "Sistema de control de parqueadero con beneficio de 2 horas gratis "
        "para miembros del gimnasio y validación obligatoria en punto de pago."
    ),
    version="0.1.0",
)


@app.get("/health", tags=["Sistema"])
def health_check() -> dict[str, str]:
    """Verifica que el servidor esté activo y respondiendo correctamente."""
    return {"status": "ok", "service": "gym-parking-system"}
