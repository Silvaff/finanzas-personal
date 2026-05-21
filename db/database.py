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


def obtener_config(clave: str, por_defecto: str = None) -> str | None:
    """Lee un valor de la tabla config."""
    with obtener_conexion() as con:
        row = con.execute("SELECT valor FROM config WHERE clave = ?", (clave,)).fetchone()
        return row["valor"] if row else por_defecto


def guardar_config(clave: str, valor: str) -> None:
    """Persiste un valor en la tabla config."""
    with obtener_conexion() as con:
        con.execute(
            "INSERT OR REPLACE INTO config (clave, valor) VALUES (?, ?)",
            (clave, str(valor)),
        )


# ---------------------------------------------------------------------------
# Ahorro mensual
# ---------------------------------------------------------------------------

def guardar_ahorro_mes(mes: str, monto: float) -> None:
    with obtener_conexion() as con:
        con.execute(
            "INSERT OR REPLACE INTO ahorro_mensual (mes, monto) VALUES (?, ?)",
            (mes, monto),
        )


def obtener_ahorros() -> list[sqlite3.Row]:
    with obtener_conexion() as con:
        return con.execute("SELECT * FROM ahorro_mensual ORDER BY mes").fetchall()


# ---------------------------------------------------------------------------
# Metas de ahorro
# ---------------------------------------------------------------------------

def insertar_meta(
    nombre: str,
    monto_objetivo: float,
    fecha_objetivo: str = None,
    descripcion: str = None,
) -> int:
    with obtener_conexion() as con:
        cur = con.execute(
            """INSERT INTO metas_ahorro (nombre, monto_objetivo, fecha_objetivo, descripcion)
               VALUES (?, ?, ?, ?)""",
            (nombre, monto_objetivo, fecha_objetivo, descripcion),
        )
        return cur.lastrowid


def actualizar_meta_monto(id_meta: int, monto_actual: float) -> None:
    with obtener_conexion() as con:
        con.execute(
            "UPDATE metas_ahorro SET monto_actual = ?, completada = (? >= monto_objetivo) WHERE id = ?",
            (monto_actual, monto_actual, id_meta),
        )


def obtener_metas() -> list[sqlite3.Row]:
    with obtener_conexion() as con:
        return con.execute(
            """SELECT * FROM metas_ahorro
               ORDER BY completada ASC,
                        CASE WHEN fecha_objetivo IS NULL THEN 1 ELSE 0 END,
                        fecha_objetivo ASC"""
        ).fetchall()


def eliminar_meta(id_meta: int) -> None:
    with obtener_conexion() as con:
        con.execute("DELETE FROM metas_ahorro WHERE id = ?", (id_meta,))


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