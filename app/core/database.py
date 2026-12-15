"""Configuración del motor SQLAlchemy 2.0 y gestión de sesiones de base de datos."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATABASE_URL

# SQLite por defecto solo permite usar una conexión en el mismo hilo que la creó.
# Como FastAPI atiende peticiones concurrentes en varios hilos, desactivamos esa
# restricción únicamente cuando la URL corresponde a SQLite.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Clase base declarativa (estilo moderno SQLAlchemy 2.0) para todos los modelos."""


def get_db() -> Generator[Session]:
    """Provee una sesión de base de datos por petición y garantiza su cierre."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
