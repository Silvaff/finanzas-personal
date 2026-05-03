import sqlite3
from pathlib import Path

# Rutas relativas a este archivo — funciona sin importar desde dónde se ejecute
RUTA_DB = Path(__file__).parent / "finanzas.db"
RUTA_SCHEMA = Path(__file__).parent / "schema.sql"


def obtener_conexion() -> sqlite3.Connection:
    """Retorna una conexión a SQLite con foreign keys activadas."""
    conexion = sqlite3.connect(RUTA_DB)
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.row_factory = sqlite3.Row
    return conexion


def inicializar_db() -> None:
    """Crea las tablas si no existen, leyendo schema.sql."""
    schema = RUTA_SCHEMA.read_text(encoding="utf-8")
    with obtener_conexion() as conexion:
        conexion.executescript(schema)


if __name__ == "__main__":
    inicializar_db()
    print(f"Base de datos inicializada en: {RUTA_DB}")