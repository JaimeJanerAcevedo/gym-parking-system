"""Configuración base y valores por defecto del sistema."""

import os

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./parking.db")

# Valores semilla (por defecto) para la configuración del negocio.
# Se guardan en la tabla ParkingConfig para poder cambiarlos sin tocar código.
DEFAULT_BUSINESS_NAME: str = "Gym Parking Central"
DEFAULT_TOTAL_SPACES: int = 200
DEFAULT_HOURLY_RATE_COP: int = 2000
DEFAULT_GYM_FREE_HOURS: int = 2
DEFAULT_EXIT_GRACE_MINUTES: int = 15

# Seguridad en kiosco: máximo de intentos fallidos al ingresar código del Gym por ticket
MAX_GYM_CODE_ATTEMPTS: int = 3
