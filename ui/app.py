import streamlit as st
import pandas as pd
from pathlib import Path
import tempfile
from claude.analisis import MODO_ACTIVO

from db.database import (
    inicializar_db,
    obtener_gastos,
    obtener_gastos_sin_categoria,
    obtener_categorias,
    insertar_categoria,
    actualizar_categoria_gasto,
)
from db.importador import importar_excel
from claude.analisis import categorizar_lote, CATEGORIAS_EJEMPLO, MODO_SIMULADO

# ---------------------------------------------------------------------------
# Configuración inicial
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Finanzas Personales",
    page_icon="💰",
    layout="wide",
)

inicializar_db()  # Crea tablas si no existen — seguro llamarlo siempre

# ---------------------------------------------------------------------------
# Sidebar — estado del sistema
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("💰 Finanzas CMR")
    if MODO_ACTIVO == "claude":
        st.success("Claude API conectada")
    elif MODO_ACTIVO == "gemini":
        st.success("Gemini API conectada")
    else:
        st.warning("Modo simulado activo — sin API key")

    st.divider()
    st.caption("Categorías disponibles")

    categorias_db = obtener_categorias()
    if not categorias_db:
        for nombre in CATEGORIAS_EJEMPLO:
            insertar_categoria(nombre)
        categorias_db = obtener_categorias()

    for cat in categorias_db:
        st.text(f"• {cat['nombre']}")

# ---------------------------------------------------------------------------
# Sección 1 — Importar Excel
# ---------------------------------------------------------------------------

st.header("1. Importar Excel CMR")

archivo = st.file_uploader(
    "Sube tu Excel mensual de CMR Falabella",
    type=["xlsx"],
)

if archivo:
    # Streamlit entrega el archivo en memoria — openpyxl necesita una ruta real
    # Solución: guardar temporalmente en disco
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        tmp.write(archivo.read())
        ruta_tmp = Path(tmp.name)

    with st.spinner("Importando..."):
        resultado = importar_excel(ruta_tmp)
        ruta_tmp.unlink()  # Eliminar archivo temporal

    st.success(f"✅ {resultado['procesadas']} filas importadas")

    if resultado["errores"]:
        with st.expander(f"⚠️ {len(resultado['errores'])} errores"):
            for e in resultado["errores"]:
                st.text(f"Fila {e['fila']}: {e['error']}")

# ---------------------------------------------------------------------------
# Sección 2 — Categorizar
# ---------------------------------------------------------------------------

st.header("2. Categorizar gastos")

sin_categoria = obtener_gastos_sin_categoria()

if sin_categoria:
    st.info(f"{len(sin_categoria)} gastos sin categorizar")

    if st.button("Categorizar con Claude"):
        categorias_db = obtener_categorias()
        nombres_categorias = [c["nombre"] for c in categorias_db]
        descripciones = [g["descripcion"] for g in sin_categoria]

        with st.spinner("Categorizando..."):
            resultados = categorizar_lote(descripciones, nombres_categorias)

        # Mapear nombre de categoría → id
        mapa_categorias = {c["nombre"]: c["id"] for c in categorias_db}

        for gasto, resultado in zip(sin_categoria, resultados):
            id_categoria = mapa_categorias.get(resultado["categoria"])
            if id_categoria:
                actualizar_categoria_gasto(
                    id_gasto=gasto["id"],
                    id_categoria=id_categoria,
                    categorizado_por=resultado["fuente"],
                )

        st.success("✅ Gastos categorizados")
        st.rerun()  # Refresca la UI para mostrar el estado actualizado
else:
    st.success("✅ Todos los gastos están categorizados")

# ---------------------------------------------------------------------------
# Sección 3 — Visualización
# ---------------------------------------------------------------------------

st.header("3. Mis gastos")

gastos = obtener_gastos()

if not gastos:
    st.info("Aún no hay gastos importados. Sube tu Excel para comenzar.")
else:
    # sqlite3.Row → lista de dicts → DataFrame
    df = pd.DataFrame([dict(g) for g in gastos])

    # Tabla completa
    st.dataframe(
        df[["fecha", "descripcion", "monto", "categoria", "categorizado_por"]],
        use_container_width=True,
    )

    st.divider()

    # Gráfico de gasto por categoría
    st.subheader("Gasto por categoría")
    gasto_por_categoria = (
        df.groupby("categoria")["monto"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )
    st.bar_chart(gasto_por_categoria.set_index("categoria"))