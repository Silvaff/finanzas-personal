from db.database import obtener_conexion

with obtener_conexion() as con:
    filas = con.execute(
        "SELECT tipo, COUNT(*) as total FROM gastos GROUP BY tipo ORDER BY total DESC"
    ).fetchall()

    for f in filas:
        print(f"{f['tipo']}: {f['total']}")
