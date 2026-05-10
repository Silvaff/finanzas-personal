import openpyxl
from pathlib import Path
from db.database import insertar_gasto, obtener_conexion


def detectar_tipo(descripcion: str) -> str:
    """Infiere el tipo de transacción a partir de la descripción."""
    desc = descripcion.upper()
    if "PAGO TARJETA" in desc:
        return "pago"
    if "DEVOLUCION" in desc:
        return "devolucion"
    if "COMISION" in desc:
        return "comision"
    return "gasto"


def limpiar_monto(valor) -> int:
    """Convierte el monto del Excel a entero limpio."""
    if isinstance(valor, str):
        valor = valor.replace(".", "").replace(",", "").replace("$", "").strip()
    return float(valor)


def limpiar_fecha(valor) -> str:
    """Convierte fecha DD/MM/AAAA a AAAA-MM-DD (formato ISO, mejor para SQLite)."""
    if isinstance(valor, str):
        dia, mes, anio = valor.strip().split("/")
        return f"{anio}-{mes}-{dia}"
    # openpyxl puede leer celdas de fecha como objetos datetime directamente
    return valor.strftime("%Y-%m-%d")


def importar_excel(ruta_archivo: str | Path) -> dict:
    """
    Lee el Excel CMR y guarda cada fila en la tabla gastos.
    Retorna un resumen con filas procesadas y errores.
    """
    ruta = Path(ruta_archivo)
    workbook = openpyxl.load_workbook(ruta, data_only=True)
    hoja = workbook.active

    filas_procesadas = 0
    errores = []

    # La primera fila es encabezado — se salta con islice o ignorando fila 1
    filas = list(hoja.iter_rows(values_only=True))
    encabezado = filas[0]
    datos = filas[1:]

    for numero, fila in enumerate(datos, start=2):
        try:
            fecha, descripcion, titular, monto, cuotas_pendientes, valor_cuota = fila

            # Saltar filas completamente vacías
            if not descripcion:
                continue

            desc_limpia = str(descripcion).strip()
            insertar_gasto(
                fecha=limpiar_fecha(fecha),
                descripcion=desc_limpia,
                titular=str(titular).strip() if titular else None,
                monto=limpiar_monto(monto),
                cuotas_pendientes=int(cuotas_pendientes) if cuotas_pendientes else 0,
                valor_cuota=int(valor_cuota) if valor_cuota else 0,
                tipo=detectar_tipo(desc_limpia),
            )
            filas_procesadas += 1

        except Exception as e:
            errores.append({"fila": numero, "error": str(e), "datos": fila})

    return {"procesadas": filas_procesadas, "errores": errores}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: uv run python db/importador.py ruta/al/archivo.xlsx")
        sys.exit(1)

    resultado = importar_excel(sys.argv[1])
    print(f"Filas importadas: {resultado['procesadas']}")
    if resultado["errores"]:
        print(f"Errores ({len(resultado['errores'])}):")
        for e in resultado["errores"]:
            print(f"  Fila {e['fila']}: {e['error']} — {e['datos']}")