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

# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

def obtener_categorias() -> list[sqlite3.Row]:
    """Retorna todas las categorías ordenadas por nombre."""
    with obtener_conexion() as conexion:
        return conexion.execute(
            "SELECT * FROM categorias ORDER BY nombre"
        ).fetchall()


def insertar_categoria(nombre: str, descripcion: str = None) -> int:
    """Inserta una categoría y retorna su id."""
    with obtener_conexion() as conexion:
        cursor = conexion.execute(
            "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?)",
            (nombre, descripcion),
        )
        return cursor.lastrowid


# ---------------------------------------------------------------------------
# Gastos
# ---------------------------------------------------------------------------

def insertar_gasto(
    fecha: str,
    descripcion: str,
    titular: str,
    monto: float,
    cuotas_pendientes: int,
    valor_cuota: int,
    tipo: str = "gasto",
) -> int:
    """Inserta un gasto sin categoría asignada y retorna su id."""
    with obtener_conexion() as conexion:
        cursor = conexion.execute(
            """
            INSERT OR IGNORE INTO gastos
                (fecha, descripcion, titular, monto, cuotas_pendientes, valor_cuota, tipo)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (fecha, descripcion, titular, monto, cuotas_pendientes, valor_cuota, tipo),
        )
        return cursor.lastrowid


def actualizar_categoria_gasto(
    id_gasto: int, id_categoria: int, categorizado_por: str
) -> None:
    """Asigna una categoría a un gasto existente."""
    with obtener_conexion() as conexion:
        conexion.execute(
            """
            UPDATE gastos
            SET id_categoria = ?, categorizado_por = ?
            WHERE id = ?
            """,
            (id_categoria, categorizado_por, id_gasto),
        )


def obtener_gastos_sin_categoria() -> list[sqlite3.Row]:
    """Retorna todos los gastos que aún no tienen categoría asignada."""
    with obtener_conexion() as conexion:
        return conexion.execute(
            "SELECT * FROM gastos WHERE id_categoria IS NULL"
        ).fetchall()


def obtener_gastos() -> list[sqlite3.Row]:
    """Retorna todos los gastos con el nombre de su categoría."""
    with obtener_conexion() as conexion:
        return conexion.execute(
            """
            SELECT g.*, c.nombre AS categoria
            FROM gastos g
            LEFT JOIN categorias c ON g.id_categoria = c.id
            ORDER BY g.fecha DESC
            """
        ).fetchall()
    
# ---------------------------------------------------------------------------
# Reglas de categorización
# ---------------------------------------------------------------------------

def insertar_regla(patron: str, id_categoria: int, prioridad: int = 0) -> int:
    """Inserta una regla de categorización y retorna su id."""
    with obtener_conexion() as conexion:
        cursor = conexion.execute(
            """
            INSERT OR IGNORE INTO reglas_categoria (patron, id_categoria, prioridad)
            VALUES (?, ?, ?)
            """,
            (patron.upper(), id_categoria, prioridad),
        )
        return cursor.lastrowid


def obtener_reglas() -> list[sqlite3.Row]:
    """Retorna todas las reglas ordenadas por prioridad descendente."""
    with obtener_conexion() as conexion:
        return conexion.execute(
            """
            SELECT r.*, c.nombre as categoria
            FROM reglas_categoria r
            JOIN categorias c ON r.id_categoria = c.id
            ORDER BY r.prioridad DESC
            """
        ).fetchall()


def aplicar_reglas(descripcion: str) -> int | None:
    """
    Busca si alguna regla coincide con la descripción.
    Retorna el id_categoria si hay match, None si no hay.
    """
    reglas = obtener_reglas()
    desc_upper = descripcion.upper()
    for regla in reglas:
        if regla["patron"] in desc_upper:
            return regla["id_categoria"]
    return None