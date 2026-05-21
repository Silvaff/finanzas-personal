import streamlit as st
import pandas as pd
import altair as alt
from pathlib import Path
from datetime import date
import calendar
import tempfile

from db.database import (
    inicializar_db,
    obtener_gastos, obtener_gastos_sin_categoria,
    obtener_categorias, insertar_categoria, actualizar_categoria_gasto,
    obtener_config, guardar_config,
    guardar_ahorro_mes, obtener_ahorros,
    insertar_meta, actualizar_meta_monto, obtener_metas, eliminar_meta,
)
from db.importador import importar_excel
from claude.analisis import categorizar_lote, CATEGORIAS_EJEMPLO, MODO_ACTIVO

# ---------------------------------------------------------------------------
# Page config + CSS
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Finanzas CMR", page_icon="💰", layout="wide")

st.markdown("""
<style>
/* ── Reset ─────────────────────────────────────────────── */
#MainMenu, footer, .stDeployButton { visibility: hidden; }
.block-container { padding-top: 1.4rem; padding-bottom: 3rem; }

/* ─────────────────────────────────────────────────────────
   PALETA ÚNICA  ·  azul #2563EB  ·  verde #059669
                    rojo #DC2626  ·  ámbar #D97706
                    gris #64748B
   ───────────────────────────────────────────────────────── */

/* ── KPI Cards ─────────────────────────────────────────── */
.kpi {
    background: #ffffff;
    border: 1.5px solid #E2E8F0;
    border-radius: 12px;
    padding: 18px 20px 16px;
    height: 100%;
    position: relative;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04), 0 4px 10px rgba(0,0,0,0.04);
    font-family: inherit;
}
/* franja superior de color */
.kpi::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    border-radius: 12px 12px 0 0;
    background: #2563EB;
}
.kpi.v::before { background: #059669; }
.kpi.r::before { background: #DC2626; }
.kpi.a::before { background: #D97706; }
.kpi.g::before { background: #94A3B8; }

.kpi-label {
    display: block;
    font-size: 0.63rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748B;          /* suficientemente oscuro para leer */
    margin-bottom: 9px;
}
.kpi-value {
    display: block;
    font-size: 1.45rem;
    font-weight: 800;
    color: #1E293B;
    letter-spacing: -0.025em;
    line-height: 1.05;
    margin-bottom: 10px;
}
.kpi-badge {
    display: inline-block;
    font-size: 0.67rem;
    font-weight: 700;
    padding: 3px 10px;
    border-radius: 99px;
}
.kpi-badge.pos { background: #DCFCE7; color: #166534; }
.kpi-badge.neg { background: #FEE2E2; color: #991B1B; }
.kpi-badge.neu { background: #F1F5F9; color: #475569; }

/* ── Ciclo de facturación ───────────────────────────────── */
.billing {
    background: linear-gradient(130deg, #1E3A8A 0%, #2563EB 100%);
    border-radius: 14px;
    padding: 20px 24px;
    color: #ffffff;
    box-shadow: 0 6px 24px rgba(37,99,235,0.32);
    margin-bottom: 6px;
    font-family: inherit;
}
.billing-label {
    font-size: 0.6rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: rgba(255,255,255,0.65);
    margin-bottom: 7px;
}
.billing-dates {
    font-size: 1.15rem;
    font-weight: 700;
    color: #ffffff;
    margin-bottom: 11px;
}
.billing-pills { display: flex; gap: 10px; flex-wrap: wrap; }
.billing-pill {
    background: rgba(255,255,255,0.16);
    border: 1px solid rgba(255,255,255,0.28);
    border-radius: 99px;
    padding: 5px 14px;
    font-size: 0.77rem;
    font-weight: 600;
    color: #ffffff;
}

/* ── Tarjetas de recomendación ──────────────────────────── */
.insight {
    display: flex;
    gap: 14px;
    background: #ffffff;
    border: 1.5px solid #E2E8F0;
    border-left: 3px solid #94A3B8;
    border-radius: 12px;
    padding: 16px 18px;
    margin: 7px 0;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    font-family: inherit;
}
.insight.r { border-left-color: #DC2626; }
.insight.a { border-left-color: #D97706; }
.insight.v { border-left-color: #059669; }

.insight-icon {
    width: 38px; height: 38px;
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.1rem; flex-shrink: 0;
}
.insight.r .insight-icon { background: #FEF2F2; }
.insight.a .insight-icon { background: #FFFBEB; }
.insight.v .insight-icon { background: #F0FDF4; }

.insight-body { flex: 1; }
.insight-title { font-size: 0.875rem; font-weight: 700; color: #1E293B; margin-bottom: 4px; }
.insight-text  { font-size: 0.80rem;  color: #475569; line-height: 1.55; margin-bottom: 8px; }
.insight-action { font-size: 0.76rem; font-weight: 700; color: #2563EB; }
.insight.r .insight-action { color: #B91C1C; }
.insight.a .insight-action { color: #92400E; }
.insight.v .insight-action { color: #065F46; }
.insight-action::before { content: "→  "; }

/* ── Divisores ──────────────────────────────────────────── */
hr {
    border: none !important;
    border-top: 1.5px solid #E2E8F0 !important;
    margin: 1.4rem 0 !important;
}
</style>
""", unsafe_allow_html=True)

inicializar_db()

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_MARCAS = [
    ("Uber Eats",     ["UBER EATS", "PAYU *UBER EATS", "PAYU*UBER EATS"]),
    ("Uber",          ["UBER TRIP", "UBER"]),
    ("Amazon",        ["AMAZON"]),
    ("Netflix",       ["NETFLIX"]),
    ("Spotify",       ["SPOTIFY"]),
    ("YouTube",       ["YOUTUBE"]),
    ("Google Play",   ["GOOGLE PLAY"]),
    ("Google",        ["GOOGLE"]),
    ("Rappi",         ["RAPPI"]),
    ("AliExpress",    ["ALIEXPRESS"]),
    ("Falabella.com", ["FALABELLA.COM"]),
    ("Falabella",     ["FALABELLA"]),
    ("Movistar",      ["MOVISTAR"]),
    ("MercadoLibre",  ["MERCADO LIBRE", "MERCADOL"]),
    ("MercadoPago",   ["MERCADOPAGO", "MP *MERCADO"]),
    ("Steam",         ["STEAM"]),
    ("Epic Games",    ["EPIC GAMES"]),
    ("EA / Origin",   ["ELECTRONIC ARTS", "EA *"]),
    ("TicketMaster",  ["TICKET MASTER", "TICKETMASTER"]),
    ("Punto Ticket",  ["PUNTO TICKET"]),
    ("Cinépolis",     ["CINEPOLIS"]),
    ("Temu",          ["TEMU"]),
    ("Entel",         ["ENTEL"]),
    ("Abastible",     ["ABASTIBLE"]),
    ("Jumbo",         ["JUMBO"]),
    ("Lider",         ["LIDER"]),
    ("Unimarc",       ["UNIMARC"]),
    ("Burger King",   ["BURGER KING"]),
    ("McDonald's",    ["MCDONALDS", "MCDONALD"]),
    ("Farmacias Ahumada", ["FARMACIAS AHUMADA"]),
    ("Salcobrand",    ["SALCOBRAND"]),
    ("Cruz Verde",    ["CRUZ VERDE"]),
]
_PREFIJOS = [
    "COMPRA EN CUOTAS ", "COMPRA DL *", "COMPRA DL*", "COMPRA DLOCAL *",
    "COMPRA MERCADOPAGO *", "COMPRA MP *", "COMPRA PAYU *", "COMPRA WWW.",
    "COMPRA WEB PAY ", "ACELERACION CAPITAL X FACTURARMP *", "COMPRA ",
]
_BUCKET_CAT = {
    "Supermercado": "Necesidades", "Salud": "Necesidades",
    "Transporte": "Necesidades",   "Servicios": "Necesidades",
    "Educación": "Necesidades",    "Hogar": "Necesidades",
    "Restaurante": "Deseos",       "Entretenimiento": "Deseos",
    "Ropa": "Deseos",              "Compras Online": "Deseos",
    "Licorería": "Deseos",
}
_NECESIDADES_COM = {"Movistar","Entel","Abastible","Lider","Jumbo","Unimarc",
                    "Salcobrand","Cruz Verde","Farmacias Ahumada"}
_DESEOS_COM      = {"Uber Eats","Rappi","Netflix","Spotify","Steam","Epic Games",
                    "Amazon","AliExpress","Temu","Cinépolis","TicketMaster",
                    "Punto Ticket","Google Play","YouTube","EA / Origin"}
COLORES = {
    # primarios — mismos que el CSS
    "azul":    "#2563EB",
    "verde":   "#059669",
    "rojo":    "#DC2626",
    "naranja": "#D97706",
    "gris":    "#64748B",
    # claros para rellenos y áreas
    "azul_cl": "#BFDBFE",
    "verde_cl": "#A7F3D0",
    # extras
    "violeta": "#7C3AED",
    "slate":   "#94A3B8",
}

# ---------------------------------------------------------------------------
# Helpers — datos
# ---------------------------------------------------------------------------

def fmt_clp(v: float) -> str:
    return f"${v:,.0f}".replace(",", ".")

def extraer_comercio(desc: str) -> str:
    d = desc.upper().strip()
    for nombre, kws in _MARCAS:
        if any(k in d for k in kws):
            return nombre
    for p in _PREFIJOS:
        if d.startswith(p):
            d = d[len(p):]
            break
    return d[:25].strip().title()

def bucket_5030(cat: str, com: str) -> str:
    if cat in _BUCKET_CAT: return _BUCKET_CAT[cat]
    if com in _NECESIDADES_COM: return "Necesidades"
    if com in _DESEOS_COM: return "Deseos"
    return "Sin clasificar"

def pendiente_lineal(s: pd.Series) -> float:
    n = len(s)
    if n < 2: return 0.0
    x = list(range(n)); y = s.tolist()
    sx, sy = sum(x), sum(y)
    sxy = sum(xi*yi for xi,yi in zip(x,y))
    sx2 = sum(xi**2 for xi in x)
    d = n*sx2 - sx**2
    return (n*sxy - sx*sy)/d if d else 0.0

def calcular_ciclo(dia: int):
    hoy = date.today()
    if hoy.day <= dia:
        mi = hoy.month-1 or 12
        ai = hoy.year if hoy.month > 1 else hoy.year-1
        ult = calendar.monthrange(ai, mi)[1]
        ini = date(ai, mi, min(dia+1, ult))
        fin = date(hoy.year, hoy.month, dia)
    else:
        ult = calendar.monthrange(hoy.year, hoy.month)[1]
        ini = date(hoy.year, hoy.month, min(dia+1, ult))
        mf = hoy.month%12+1; af = hoy.year+(1 if hoy.month==12 else 0)
        fin = date(af, mf, min(dia, calendar.monthrange(af, mf)[1]))
    return ini, fin, (fin-hoy).days

def cargar_df() -> pd.DataFrame:
    rows = obtener_gastos()
    if not rows: return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["mes"] = df["fecha"].dt.to_period("M").astype(str)
    df["categoria"] = df["categoria"].fillna("Sin categoría")
    df["comercio"] = df["descripcion"].apply(extraer_comercio)
    return df

# ---------------------------------------------------------------------------
# Helpers — HTML
# ---------------------------------------------------------------------------

def kpi_html(label, value, delta=None, delta_type="neu", variant="") -> str:
    badge = (f'<span class="kpi-badge {delta_type}">{delta}</span>' if delta else "")
    return (
        f'<div class="kpi {variant.strip()}">'
        f'<span class="kpi-label">{label}</span>'
        f'<span class="kpi-value">{value}</span>'
        f'{badge}'
        f'</div>'
    )

def cierre_html(ini, fin, dias, gasto) -> str:
    mn = ["","Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"]
    fd = lambda d: f"{d.day} {mn[d.month]}"
    alerta = "🔴" if dias <= 3 else ("🟡" if dias <= 7 else "🟢")
    return (
        f'<div class="billing">'
        f'<div class="billing-label">Ciclo de facturación activo</div>'
        f'<div class="billing-dates">{fd(ini)} &rarr; {fd(fin)} {ini.year}</div>'
        f'<div class="billing-pills">'
        f'<span class="billing-pill">{alerta} Cierra en {dias} días</span>'
        f'<span class="billing-pill">💳 {fmt_clp(gasto)} acumulado</span>'
        f'</div>'
        f'</div>'
    )

def rec_html(emoji, titulo, texto, accion) -> str:
    css = {"🔴": "r", "🟡": "a", "🟢": "v"}.get(emoji, "a")
    return (
        f'<div class="insight {css}">'
        f'<div class="insight-icon">{emoji}</div>'
        f'<div class="insight-body">'
        f'<div class="insight-title">{titulo}</div>'
        f'<div class="insight-text">{texto}</div>'
        f'<div class="insight-action">{accion}</div>'
        f'</div>'
        f'</div>'
    )

# ---------------------------------------------------------------------------
# Sidebar — navegación + acciones
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown(
        '<div style="padding:4px 0 12px;font-size:1.15rem;font-weight:800;'
        'letter-spacing:-0.02em;color:#0D1B2A;">💰 Finanzas CMR</div>',
        unsafe_allow_html=True,
    )
    modo_icon  = {"claude":"🟢","gemini":"🟢","ollama":"🟡"}.get(MODO_ACTIVO,"🔴")
    modo_label = {"claude":"Claude API","gemini":"Gemini API","ollama":"Ollama local"}.get(MODO_ACTIVO,"Sin IA")
    st.markdown(
        f'<div style="font-size:0.7rem;font-weight:600;color:#94A3B8;'
        f'text-transform:uppercase;letter-spacing:0.07em;margin-bottom:4px;">'
        f'{modo_icon} IA · {modo_label}</div>',
        unsafe_allow_html=True,
    )

    st.divider()

    pagina = st.radio(
        "Navegación",
        ["📊 Resumen", "🏪 Comercios", "💡 Salud Financiera",
         "🎯 Metas de Ahorro", "🏦 Jubilación", "📋 Detalle", "🤖 Categorizar"],
        label_visibility="collapsed",
    )

    st.divider()
    st.subheader("📤 Importar Excel")
    archivo = st.file_uploader("Excel CMR Falabella", type=["xlsx"],
                                label_visibility="collapsed")
    if archivo:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(archivo.read())
            ruta_tmp = Path(tmp.name)
        with st.spinner("Importando..."):
            resultado = importar_excel(ruta_tmp)
            ruta_tmp.unlink()
        st.success(f"{resultado['procesadas']} filas importadas")
        if resultado["errores"]:
            with st.expander(f"⚠️ {len(resultado['errores'])} errores"):
                for e in resultado["errores"]:
                    st.text(f"Fila {e['fila']}: {e['error']}")
        st.rerun()

    st.divider()
    st.subheader("⚙️ Configuración")
    dia_cierre_g = int(obtener_config("dia_cierre", "0"))
    dia_cierre = st.number_input("Día cierre tarjeta CMR", min_value=0, max_value=31,
                                  value=dia_cierre_g, step=1,
                                  help="Día del mes en que cierra tu estado CMR. 0 = desactivado.")
    if dia_cierre != dia_cierre_g:
        guardar_config("dia_cierre", str(dia_cierre))

    st.divider()
    categorias_db = obtener_categorias()
    if not categorias_db:
        for n in CATEGORIAS_EJEMPLO: insertar_categoria(n)
        categorias_db = obtener_categorias()
    st.caption(f"Categorías ({len(categorias_db)})")
    for c in categorias_db:
        st.text(f"• {c['nombre']}")

# ---------------------------------------------------------------------------
# Datos globales
# ---------------------------------------------------------------------------

df = cargar_df()
ahorros_raw = obtener_ahorros()
df_ahorros = (pd.DataFrame([dict(r) for r in ahorros_raw])
              if ahorros_raw else pd.DataFrame(columns=["mes","monto"]))

# ===========================================================================
# PÁGINA: RESUMEN
# ===========================================================================

if pagina == "📊 Resumen":
    if df.empty:
        st.info("Importa tu Excel CMR desde el menú lateral para comenzar.")
    else:
        st.markdown('<h2 style="margin-bottom:0.1rem">📊 Resumen</h2>', unsafe_allow_html=True)
        st.caption("Vista consolidada de tus movimientos CMR Falabella")
        df_g = df[df["tipo"]=="gasto"]
        gastos_reales = df_g["monto"].sum()
        pagos         = df[df["tipo"]=="pago"]["monto"].sum()
        comisiones    = df[df["tipo"]=="comision"]["monto"].sum()
        devoluciones  = df[df["tipo"]=="devolucion"]["monto"].sum()
        neto          = gastos_reales - devoluciones

        c1,c2,c3,c4,c5 = st.columns(5)
        c1.markdown(kpi_html("Gastos reales", fmt_clp(gastos_reales)), unsafe_allow_html=True)
        c2.markdown(kpi_html("Pagos tarjeta", fmt_clp(pagos), variant="v"), unsafe_allow_html=True)
        c3.markdown(kpi_html("Comisiones", fmt_clp(comisiones), variant="r"), unsafe_allow_html=True)
        c4.markdown(kpi_html("Devoluciones", fmt_clp(devoluciones), variant="g"), unsafe_allow_html=True)
        c5.markdown(kpi_html("Neto (gastos−dev.)", fmt_clp(neto)), unsafe_allow_html=True)

        st.divider()
        col_mes, col_cat = st.columns([3, 2])

        with col_mes:
            st.subheader("Gasto real por mes")
            df_mes = (df_g.groupby("mes")["monto"].sum()
                      .reset_index().sort_values("mes")
                      .rename(columns={"monto":"total"}))
            bars = (alt.Chart(df_mes)
                    .mark_bar(color=COLORES["azul"], cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                    .encode(x=alt.X("mes:O", title="Mes", sort=None, axis=alt.Axis(labelAngle=-35)),
                            y=alt.Y("total:Q", title="CLP"),
                            tooltip=["mes", alt.Tooltip("total:Q", title="Gasto", format=",.0f")]))
            avg_line = (alt.Chart(pd.DataFrame({"y":[df_mes["total"].mean()]}))
                        .mark_rule(color=COLORES["naranja"], strokeDash=[6,3], strokeWidth=1.8)
                        .encode(y="y:Q", tooltip=[alt.Tooltip("y:Q", title="Promedio", format=",.0f")]))
            st.altair_chart((bars+avg_line).properties(height=280), width="stretch")
            st.caption("Línea naranja: promedio mensual")

        with col_cat:
            st.subheader("Por categoría")
            df_cat = (df_g.groupby("categoria")["monto"].sum()
                      .sort_values(ascending=False).reset_index()
                      .rename(columns={"monto":"total"}))
            st.altair_chart(
                alt.Chart(df_cat)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(x=alt.X("total:Q", title="CLP"),
                        y=alt.Y("categoria:N", sort="-x", title=""),
                        color=alt.Color("categoria:N", scale=alt.Scale(scheme="tableau10"), legend=None),
                        tooltip=["categoria", alt.Tooltip("total:Q", title="Total", format=",.0f")])
                .properties(height=280),
                width="stretch",
            )

        st.divider()
        st.subheader("Por tipo de movimiento")
        df_tipo = (df.groupby("tipo")
                   .agg(cantidad=("id","count"), total=("monto","sum"))
                   .reset_index().sort_values("total", ascending=False))
        _tipo_colors = {"gasto": COLORES["azul"], "pago": COLORES["verde"],
                        "comision": COLORES["rojo"], "devolucion": COLORES["naranja"]}
        tipo_chart = (
            alt.Chart(df_tipo)
            .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5)
            .encode(
                x=alt.X("total:Q", title="CLP"),
                y=alt.Y("tipo:N", sort="-x", title=""),
                color=alt.Color("tipo:N", scale=alt.Scale(
                    domain=list(_tipo_colors.keys()),
                    range=list(_tipo_colors.values())), legend=None),
                tooltip=["tipo", alt.Tooltip("cantidad:Q", title="Movimientos"),
                         alt.Tooltip("total:Q", title="Total CLP", format=",.0f")]
            ).properties(height=160)
        )
        st.altair_chart(tipo_chart, width="stretch")

# ===========================================================================
# PÁGINA: COMERCIOS
# ===========================================================================

elif pagina == "🏪 Comercios":
    if df.empty:
        st.info("Sin datos.")
    else:
        st.markdown('<h2 style="margin-bottom:0.1rem">🏪 Comercios</h2>', unsafe_allow_html=True)
        st.caption("Análisis por establecimiento y marca")
        df_gc = df[df["tipo"]=="gasto"]
        col_f1, col_f2 = st.columns([4,1])
        meses_c = sorted(df_gc["mes"].unique())
        mes_c = col_f1.multiselect("Mes", meses_c, default=meses_c)
        top_n = col_f2.slider("Top N", 5, 30, 15)

        df_c = df_gc[df_gc["mes"].isin(mes_c if mes_c else meses_c)]
        df_agg = (df_c.groupby("comercio")
                  .agg(transacciones=("id","count"), total=("monto","sum"))
                  .reset_index().sort_values("total", ascending=False).head(top_n))
        total_p = df_c["monto"].sum()
        df_agg["pct"] = (df_agg["total"]/total_p*100).round(1)

        st.altair_chart(
            alt.Chart(df_agg)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(x=alt.X("total:Q", title="CLP"),
                    y=alt.Y("comercio:N", sort="-x", title=""),
                    color=alt.Color("total:Q", scale=alt.Scale(scheme="blues"), legend=None),
                    tooltip=["comercio",
                             alt.Tooltip("transacciones:Q", title="Transacciones"),
                             alt.Tooltip("total:Q", title="Total", format=",.0f"),
                             alt.Tooltip("pct:Q", title="% período", format=".1f")])
            .properties(height=max(300, top_n*22)),
            width="stretch",
        )

        if len(mes_c) > 1:
            st.subheader("Evolución mensual — top 5")
            top5 = df_agg["comercio"].head(5).tolist()
            df_ev = (df_c[df_c["comercio"].isin(top5)]
                     .groupby(["mes","comercio"])["monto"].sum()
                     .reset_index().rename(columns={"monto":"total"}))
            st.altair_chart(
                alt.Chart(df_ev)
                .mark_line(point=alt.OverlayMarkDef(size=60))
                .encode(x=alt.X("mes:O", sort=None),
                        y=alt.Y("total:Q", title="CLP"),
                        color=alt.Color("comercio:N"),
                        tooltip=["mes","comercio", alt.Tooltip("total:Q", format=",.0f")])
                .properties(height=260),
                width="stretch",
            )

        st.divider()
        df_t = df_agg.copy()
        df_t["Total"] = df_t["total"].apply(fmt_clp)
        df_t["% período"] = df_t["pct"].apply(lambda x: f"{x}%")
        st.dataframe(df_t[["comercio","transacciones","Total","% período"]]
                     .rename(columns={"comercio":"Comercio","transacciones":"Transacciones"}),
                     hide_index=True, width="stretch")

        st.divider()
        st.subheader("Detalle por comercio")
        com_sel = st.selectbox("Selecciona un comercio", df_agg["comercio"].tolist())
        if com_sel:
            df_tx = (df_c[df_c["comercio"]==com_sel]
                     [["fecha","descripcion","monto","categoria","mes"]]
                     .assign(fecha=lambda d: d["fecha"].dt.strftime("%Y-%m-%d"))
                     .sort_values("fecha", ascending=False)
                     .rename(columns={"fecha":"Fecha","descripcion":"Descripción",
                                      "monto":"Monto","categoria":"Categoría","mes":"Mes"}))
            t = df_tx["Monto"].sum()
            st.caption(f"{len(df_tx)} transacciones · Total: {fmt_clp(t)} · Promedio: {fmt_clp(t/len(df_tx))}")
            st.dataframe(df_tx, hide_index=True, width="stretch")

# ===========================================================================
# PÁGINA: SALUD FINANCIERA
# ===========================================================================

elif pagina == "💡 Salud Financiera":
    st.markdown('<h2 style="margin-bottom:0.1rem">💡 Salud Financiera</h2>', unsafe_allow_html=True)
    st.caption("Regla 50/30/20, tendencias y recomendaciones personalizadas")
    col_inp, col_hint = st.columns([2,3])
    renta_g = int(obtener_config("renta_liquida","0"))
    renta = col_inp.number_input("Renta líquida mensual (CLP)", min_value=0,
                                  value=renta_g, step=10_000, format="%d",
                                  help="Sueldo neto después de AFP (~10%), salud (~7%) y descuentos legales.")
    if renta != renta_g: guardar_config("renta_liquida", str(renta))
    col_hint.caption("💡 Sueldo neto: aprox. 20-25% menos que el bruto por AFP, FONASA/Isapre y otros descuentos.")

    if df.empty:
        st.info("Importa datos para ver el análisis.")
    elif renta == 0:
        st.info("Ingresa tu renta líquida mensual para activar el análisis.")
    else:
        df_g = df[df["tipo"]=="gasto"].copy()
        mes_max = df_g["mes"].max()
        df_an = df_g[df_g["mes"] < mes_max] if df_g[df_g["mes"]==mes_max]["fecha"].dt.day.max() < 15 else df_g
        gpm = df_an.groupby("mes")["monto"].sum().sort_index()
        gasto_prom = gpm.mean()
        gasto_actual = df_g[df_g["mes"]==mes_max]["monto"].sum()
        meses_n = len(gpm)
        slope = pendiente_lineal(gpm)
        pct_tend = slope/gasto_prom*100 if gasto_prom else 0
        ahorro_pot = renta - gasto_prom
        ratio = gasto_prom/renta

        if dia_cierre > 0:
            ini_c, fin_c, dias_c = calcular_ciclo(dia_cierre)
            gasto_ciclo = df_g[(df_g["fecha"].dt.date>=ini_c)&(df_g["fecha"].dt.date<=date.today())]["monto"].sum()
            st.markdown(cierre_html(ini_c, fin_c, dias_c, gasto_ciclo), unsafe_allow_html=True)
            st.write("")

        # KPIs
        c1,c2,c3,c4 = st.columns(4)
        rv = "v" if ratio<0.6 else ("a" if ratio<0.8 else "r")
        rd = "Saludable ✓" if ratio<0.6 else ("En rango" if ratio<0.8 else "Revisar ⚠")
        rdt = "pos" if ratio<0.6 else ("neu" if ratio<0.8 else "neg")
        c1.markdown(kpi_html("Gasto promedio / Renta", f"{ratio*100:.1f}%", rd, rdt, rv), unsafe_allow_html=True)
        c2.markdown(kpi_html(f"Gasto {mes_max}", fmt_clp(gasto_actual),
                              f"{gasto_actual/renta*100:.1f}% del ingreso",
                              "neg" if gasto_actual>renta else "neu"), unsafe_allow_html=True)
        aho_v = "v" if ahorro_pot>0 else "r"
        aho_d = f"{ahorro_pot/renta*100:.1f}% del ingreso" if ahorro_pot>0 else "Déficit"
        aho_dt = "pos" if ahorro_pot>0 else "neg"
        c3.markdown(kpi_html("Ahorro potencial/mes", fmt_clp(max(ahorro_pot,0)), aho_d, aho_dt, aho_v), unsafe_allow_html=True)
        tv = "r" if pct_tend>5 else ("v" if pct_tend<-5 else "g")
        td = f"↑ {pct_tend:.1f}%/mes" if pct_tend>5 else (f"↓ {abs(pct_tend):.1f}%/mes" if pct_tend<-5 else "Estable")
        tdt = "neg" if pct_tend>5 else ("pos" if pct_tend<-5 else "neu")
        c4.markdown(kpi_html("Tendencia mensual", f"{'+' if pct_tend>0 else ''}{pct_tend:.1f}%", td, tdt, tv), unsafe_allow_html=True)

        st.divider()

        # Gráfico histórico
        st.subheader("Historial de gasto mensual")
        df_h = gpm.reset_index().rename(columns={"monto":"total"})
        df_h["tend"] = [gasto_prom + slope*(i-(meses_n-1)/2) for i in range(meses_n)]
        df_h["renta"] = renta
        bars_h = (alt.Chart(df_h).mark_bar(color=COLORES["azul"], opacity=0.85,
                                            cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                  .encode(x=alt.X("mes:O", sort=None, axis=alt.Axis(labelAngle=-35)),
                          y=alt.Y("total:Q", title="CLP"),
                          tooltip=["mes", alt.Tooltip("total:Q", title="Gasto", format=",.0f")]))
        tend_l = (alt.Chart(df_h).mark_line(color=COLORES["rojo"], strokeDash=[6,3], strokeWidth=2)
                  .encode(x=alt.X("mes:O", sort=None), y="tend:Q"))
        renta_l = (alt.Chart(df_h).mark_rule(color=COLORES["verde"], strokeDash=[4,4], strokeWidth=1.8)
                   .encode(y="renta:Q", tooltip=[alt.Tooltip("renta:Q", title="Renta", format=",.0f")]))
        st.altair_chart((bars_h+tend_l+renta_l).properties(height=280), width="stretch")
        st.caption("Línea roja: tendencia &nbsp;·&nbsp; Línea verde: renta líquida")

        st.divider()

        # 50/30/20
        st.subheader("Distribución 50/30/20")
        st.caption("Método Elizabeth Warren: **50%** necesidades · **30%** deseos · **20%** ahorro")
        df_g["bucket"] = df_g.apply(lambda r: bucket_5030(r["categoria"], r["comercio"]), axis=1)
        bt = df_g.groupby("bucket")["monto"].sum()
        nec, des, sc = bt.get("Necesidades",0), bt.get("Deseos",0), bt.get("Sin clasificar",0)
        tg = nec+des+sc
        pn,pd_,ps,pa = nec/renta*100, des/renta*100, sc/renta*100, max(0,(renta-tg)/renta*100)

        d5030 = pd.DataFrame([
            {"Categoría":"Necesidades","Tipo":"Real","Pct":round(pn,1)},
            {"Categoría":"Deseos","Tipo":"Real","Pct":round(pd_,1)},
            {"Categoría":"Ahorro","Tipo":"Real","Pct":round(pa,1)},
            {"Categoría":"Sin clasificar","Tipo":"Real","Pct":round(ps,1)},
            {"Categoría":"Necesidades","Tipo":"Ideal","Pct":50},
            {"Categoría":"Deseos","Tipo":"Ideal","Pct":30},
            {"Categoría":"Ahorro","Tipo":"Ideal","Pct":20},
            {"Categoría":"Sin clasificar","Tipo":"Ideal","Pct":0},
        ])
        st.altair_chart(
            alt.Chart(d5030).mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(x=alt.X("Pct:Q", title="% del ingreso"),
                    y=alt.Y("Categoría:N", sort=["Necesidades","Deseos","Ahorro","Sin clasificar"], title=""),
                    color=alt.Color("Tipo:N", scale=alt.Scale(domain=["Real","Ideal"],
                                                               range=[COLORES["azul"],"#D5D8DC"])),
                    yOffset="Tipo:N",
                    tooltip=["Categoría","Tipo", alt.Tooltip("Pct:Q", format=".1f", title="%")])
            .properties(height=220),
            width="stretch",
        )
        cn,cd,ca,csc = st.columns(4)
        cn.markdown(kpi_html("Necesidades",f"{pn:.1f}%","ideal 50%","neu"), unsafe_allow_html=True)
        cd.markdown(kpi_html("Deseos",f"{pd_:.1f}%","ideal 30%","neu"), unsafe_allow_html=True)
        ca.markdown(kpi_html("Ahorro real",f"{pa:.1f}%",
                              "✓ Sobre meta" if pa>=20 else f"{20-pa:.1f}pp bajo meta",
                              "pos" if pa>=20 else "neg","v" if pa>=20 else "r"), unsafe_allow_html=True)
        csc.markdown(kpi_html("Sin clasificar",f"{ps:.1f}%","categoriza para mejorar","neu"), unsafe_allow_html=True)

        st.divider()

        # Ahorro mensual registrado
        st.subheader("Ahorro mensual registrado")
        st.caption("Registra cuánto ahorraste o transferiste a una cuenta separada cada mes.")
        meses_d = sorted(df_g["mes"].unique())
        ca1,ca2,ca3 = st.columns([2,2,1])
        mes_aho = ca1.selectbox("Mes", meses_d, index=len(meses_d)-1, key="mes_aho")
        aho_ex = (df_ahorros[df_ahorros["mes"]==mes_aho]["monto"].values[0]
                  if not df_ahorros.empty and mes_aho in df_ahorros["mes"].values else 0)
        monto_aho = ca2.number_input("Monto ahorrado (CLP)", min_value=0,
                                      value=int(aho_ex), step=5_000, format="%d")
        if ca3.button("Guardar", use_container_width=True):
            guardar_ahorro_mes(mes_aho, monto_aho)
            st.rerun()

        if not df_ahorros.empty:
            df_ap = gpm.reset_index().rename(columns={"monto":"gasto"})
            df_ap["potencial"] = (renta - df_ap["gasto"]).clip(lower=0)
            df_ap = df_ap.merge(df_ahorros.rename(columns={"monto":"real"}), on="mes", how="left").fillna({"real":0})
            df_am = df_ap.melt(id_vars="mes", value_vars=["potencial","real"],
                               var_name="Tipo", value_name="monto")
            df_am["Tipo"] = df_am["Tipo"].map({"potencial":"Potencial","real":"Registrado"})
            st.altair_chart(
                alt.Chart(df_am).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                .encode(x=alt.X("mes:O", sort=None, axis=alt.Axis(labelAngle=-35)),
                        y=alt.Y("monto:Q", title="CLP"),
                        color=alt.Color("Tipo:N", scale=alt.Scale(
                            domain=["Potencial","Registrado"],
                            range=[COLORES["azul_cl"], COLORES["verde"]])),
                        xOffset="Tipo:N",
                        tooltip=["mes","Tipo", alt.Tooltip("monto:Q", title="Monto", format=",.0f")])
                .properties(height=240),
                width="stretch",
            )
            aho_real_p = df_ahorros["monto"].mean()
            tasa = aho_real_p/renta*100
            efic = aho_real_p/max(ahorro_pot,1)*100
            cr1,cr2 = st.columns(2)
            cr1.markdown(kpi_html("Promedio ahorro registrado", fmt_clp(aho_real_p),
                                   f"{tasa:.1f}% de tu renta",
                                   "pos" if tasa>=10 else "neg","v" if tasa>=10 else "r"),
                         unsafe_allow_html=True)
            cr2.markdown(kpi_html("Eficiencia de ahorro", f"{efic:.1f}%",
                                   "del potencial que realmente ahorras",
                                   "pos" if efic>=50 else "neg"),
                         unsafe_allow_html=True)

        st.divider()

        # Impacto comercios
        st.subheader("Comercios con mayor impacto en tu renta")
        df_imp = (df_g.groupby("comercio")["monto"].sum()
                  .reset_index().sort_values("monto", ascending=False).head(10))
        df_imp["% renta"] = (df_imp["monto"]/renta*100).round(1)
        df_imp["Prom/mes"] = (df_imp["monto"]/max(meses_n,1)).apply(fmt_clp)
        df_imp["Total"] = df_imp["monto"].apply(fmt_clp)
        st.dataframe(df_imp[["comercio","Total","Prom/mes","% renta"]]
                     .rename(columns={"comercio":"Comercio","% renta":"% de tu renta"}),
                     hide_index=True, width="stretch")

        st.divider()

        # Recomendaciones
        st.subheader("Recomendaciones")
        aho_mens_r = df_ahorros["monto"].mean() if not df_ahorros.empty else ahorro_pot*0.3
        recs = []

        if ratio>0.9:
            recs.append(("🔴","Gastos sobre el 90% de tu ingreso",
                f"Tu gasto promedio ({fmt_clp(gasto_prom)}/mes) deja solo {fmt_clp(renta-gasto_prom)} disponibles.",
                "Identifica los 3 comercios de mayor gasto y define un límite mensual por categoría."))
        elif ratio>0.75:
            recs.append(("🟡","Margen de ahorro ajustado",
                f"Gastas el {ratio*100:.0f}% de tu renta. Se recomienda no superar el 75-80%.",
                f"Transfiere ${renta*0.05:,.0f} CLP a ahorro el día que recibes tu sueldo (antes de gastar)."))
        else:
            recs.append(("🟢","Ratio de gasto saludable",
                f"Gastas el {ratio*100:.0f}% de tu renta — dentro del rango ideal.",
                f"Destina el excedente (~{fmt_clp(ahorro_pot)}/mes) a APV o fondo de emergencia."))

        if aho_mens_r>0:
            fondo = gasto_prom*3
            mf = fondo/aho_mens_r
            recs.append(("🟡","Fondo de emergencia (3 meses de gastos)",
                f"Necesitas {fmt_clp(fondo)}. Con {fmt_clp(aho_mens_r)}/mes lo logras en ~{mf:.0f} meses.",
                "Abre una cuenta 2 o cuenta digital separada exclusivamente para emergencias."))

        if pct_tend>8 and meses_n>=3:
            recs.append(("🔴",f"Gasto creciendo {pct_tend:.1f}% por mes",
                f"Tendencia al alza sostenida. En 6 meses gastarías {fmt_clp(gasto_prom+slope*6)}/mes.",
                "Revisa en 🏪 Comercios qué rubros crecieron y pon un límite mensual."))

        com_mens = df[df["tipo"]=="comision"]["monto"].sum()/max(meses_n,1)
        if com_mens>renta*0.005:
            recs.append(("🟡",f"Comisiones CMR: {fmt_clp(com_mens)}/mes",
                f"Son {fmt_clp(com_mens*12)} al año. La tasa de interés de tarjetas puede superar el 30% anual (CMF).",
                "Paga el total del estado de cuenta cada mes. Si no puedes, liquida la deuda CMR antes de ahorrar."))

        if pd_>35:
            recs.append(("🟡",f"Deseos: {pd_:.0f}% del ingreso (ideal 30%)",
                f"Estás {pd_-30:.0f} puntos sobre el límite recomendado.",
                "Revisa suscripciones activas (streaming, apps) y delivery. Cancela lo que no usaste este mes."))

        uber_m = df_g[df_g["comercio"].isin(["Uber","Uber Eats","Rappi"])]["monto"].sum()/max(meses_n,1)
        if uber_m>renta*0.03:
            recs.append(("🟡",f"Delivery y transporte app: {fmt_clp(uber_m)}/mes",
                f"Equivale al {uber_m/renta*100:.1f}% de tu renta ({fmt_clp(uber_m*12)} al año).",
                "Cocina en casa 2-3 días más por semana y usa Bip! para rutas frecuentes."))

        if ratio<0.7:
            recs.append(("🟢","APV — Ahorro Previsional Voluntario",
                "Tienes margen para el APV. El Estado bonifica hasta 15% de lo depositado (Régimen A para ingresos medios).",
                f"Con {fmt_clp(renta*0.1)}/mes al APV el Estado agrega ~{fmt_clp(renta*0.015)}/mes extra. Disponible en tu AFP, banco o corredora."))

        for emoji,titulo,texto,accion in recs:
            st.markdown(rec_html(emoji,titulo,texto,accion), unsafe_allow_html=True)

# ===========================================================================
# PÁGINA: METAS DE AHORRO
# ===========================================================================

elif pagina == "🎯 Metas de Ahorro":
    st.markdown('<h2 style="margin-bottom:0.1rem">🎯 Metas de Ahorro</h2>', unsafe_allow_html=True)
    st.caption("Seguimiento de tus objetivos financieros con plan de acción")

    metas_list = obtener_metas()
    aho_prom = df_ahorros["monto"].mean() if not df_ahorros.empty else 0

    # Resumen global
    if metas_list:
        total_obj = sum(m["monto_objetivo"] for m in metas_list if not m["completada"])
        total_act = sum(m["monto_actual"]   for m in metas_list if not m["completada"])
        pct_glob  = total_act/total_obj*100 if total_obj > 0 else 0

        cg1,cg2,cg3 = st.columns(3)
        cg1.markdown(kpi_html("Metas activas", str(sum(1 for m in metas_list if not m["completada"]))),
                     unsafe_allow_html=True)
        cg2.markdown(kpi_html("Total objetivo", fmt_clp(total_obj)), unsafe_allow_html=True)
        cg3.markdown(kpi_html("Total ahorrado", fmt_clp(total_act),
                               f"{pct_glob:.1f}% del objetivo global",
                               "pos" if pct_glob>=50 else "neu", "v" if pct_glob>=50 else ""),
                     unsafe_allow_html=True)
        st.write("")

    # Metas en progreso
    pendientes  = [dict(m) for m in metas_list if not m["completada"]]
    completadas = [dict(m) for m in metas_list if  m["completada"]]

    if not pendientes and not completadas:
        st.info("No tienes metas todavía. Crea tu primera meta en el formulario de abajo.")

    for m in pendientes:
        obj = m["monto_objetivo"]
        act = m["monto_actual"]
        pct = min(act/obj, 1.0) if obj > 0 else 0
        restante = max(obj - act, 0)

        with st.container(border=True):
            col_l, col_r = st.columns([3, 1])

            with col_l:
                emoji_prog = "🎉" if pct>=1 else ("🔥" if pct>=0.75 else ("📈" if pct>=0.4 else "🎯"))
                st.markdown(f"**{emoji_prog} {m['nombre']}**")
                if m["descripcion"]:
                    st.caption(m["descripcion"])

                bar_color = "#1E8449" if pct>=1 else ("#CA6F1E" if pct>=0.6 else "#2E86C1")
                st.progress(pct)

                ci1, ci2, ci3 = st.columns(3)
                ci1.metric("Ahorrado", fmt_clp(act))
                ci2.metric("Objetivo",  fmt_clp(obj))
                ci3.metric("Faltan",    fmt_clp(restante))

                if pct >= 1:
                    st.success("¡Meta alcanzada!")
                elif aho_prom > 0:
                    meses_eta = restante / aho_prom
                    fecha_txt = f" · Fecha objetivo: {m['fecha_objetivo']}" if m["fecha_objetivo"] else ""
                    st.caption(f"⏱ ETA con tu ritmo de ahorro: **~{meses_eta:.0f} meses**{fecha_txt}")
                elif m["fecha_objetivo"]:
                    st.caption(f"📅 Fecha objetivo: {m['fecha_objetivo']}")

            with col_r:
                st.markdown("**Actualizar**")
                nuevo = st.number_input("Monto actual (CLP)", min_value=0,
                                         value=int(act), step=5_000, format="%d",
                                         key=f"inp_{m['id']}", label_visibility="collapsed")
                if st.button("💾 Guardar", key=f"upd_{m['id']}", use_container_width=True):
                    actualizar_meta_monto(m["id"], nuevo)
                    st.rerun()
                if st.button("🗑 Eliminar", key=f"del_{m['id']}", use_container_width=True,
                              type="secondary"):
                    eliminar_meta(m["id"])
                    st.rerun()

            # ── Plan de ahorro ────────────────────────────────────────────
            if pct < 1 and restante > 0 and not df.empty:
                st.divider()

                df_gm = df[df["tipo"] == "gasto"].copy()
                df_gm["bucket"] = df_gm.apply(
                    lambda r: bucket_5030(r["categoria"], r["comercio"]), axis=1
                )
                meses_gm = max(df_gm["mes"].nunique(), 1)

                # ¿Cuánto necesitas ahorrar?
                st.markdown("**¿Cuánto necesitas ahorrar por mes?**")

                aho_req = None
                if m["fecha_objetivo"]:
                    try:
                        hoy = date.today()
                        fobj = date.fromisoformat(m["fecha_objetivo"])
                        meses_hasta = max(1, (fobj.year - hoy.year) * 12 + fobj.month - hoy.month)
                        aho_req = restante / meses_hasta

                        pr1, pr2, pr3 = st.columns(3)
                        pr1.metric(f"Para llegar al {m['fecha_objetivo']}", fmt_clp(aho_req) + "/mes")
                        pr2.metric("Tu ritmo actual",
                                   fmt_clp(aho_prom) + "/mes" if aho_prom > 0 else "Sin datos aún")
                        gap = aho_req - aho_prom
                        if gap > 0:
                            pr3.metric("Necesitas sumar", fmt_clp(gap) + "/mes adicionales",
                                       delta="sobre tu ahorro actual", delta_color="inverse")
                        else:
                            pr3.metric("Estado", "✓ En camino",
                                       delta=f"{fmt_clp(abs(gap))}/mes de margen",
                                       delta_color="normal")
                    except Exception:
                        aho_req = None

                if aho_req is None:
                    st.caption("Sin fecha objetivo definida — elige un plazo:")
                    sc1, sc2, sc3 = st.columns(3)
                    for col, meses_pl in zip([sc1, sc2, sc3], [6, 12, 24]):
                        req = restante / meses_pl
                        gap_txt = (f"+{fmt_clp(req - aho_prom)}/mes vs actual"
                                   if aho_prom > 0 and req > aho_prom
                                   else ("✓ alcanzable" if aho_prom >= req else ""))
                        dcolor = "inverse" if aho_prom > 0 and req > aho_prom else "normal"
                        col.metric(f"En {meses_pl} meses", fmt_clp(req) + "/mes",
                                   delta=gap_txt or None, delta_color=dcolor)

                # ¿Qué gastos recortar?
                target_aho = (max((aho_req or 0) - aho_prom, 0)
                              if (aho_req and aho_prom > 0 and aho_req > aho_prom)
                              else restante / 12)

                df_des = df_gm[df_gm["bucket"] == "Deseos"]
                if not df_des.empty and target_aho > 500:
                    st.markdown(f"**¿Qué podrías recortar para liberar {fmt_clp(target_aho)}/mes?**")

                    com_avg = (
                        df_des.groupby("comercio")["monto"].sum() / meses_gm
                    ).sort_values(ascending=False)

                    filas = []
                    for com, avg_m in com_avg.items():
                        if avg_m < 1_000:
                            continue
                        # elige el porcentaje de reducción más cercano al target
                        for pct_red in [0.5, 0.4, 0.3, 0.2]:
                            filas.append({
                                "_com": com, "_avg": avg_m,
                                "_pct": pct_red, "_aho": avg_m * pct_red,
                            })
                            break  # una sugerencia por comercio

                    # eliminar duplicados, ordenar por cercanía al target
                    seen_c: set = set()
                    sugs = []
                    for f in sorted(filas, key=lambda x: abs(x["_aho"] - target_aho)):
                        if f["_com"] not in seen_c:
                            seen_c.add(f["_com"])
                            sugs.append(f)

                    top = sugs[:5]
                    if top:
                        df_sugs = pd.DataFrame([{
                            "Comercio":      s["_com"],
                            "Gastas/mes":    fmt_clp(s["_avg"]),
                            "Si reduces":    f"{int(s['_pct']*100)}%",
                            "Liberas/mes":   fmt_clp(s["_aho"]),
                        } for s in top])
                        st.dataframe(df_sugs, hide_index=True, width="stretch")

                        # cuántas filas cubren el target
                        cum, covered = 0.0, []
                        for s in top:
                            cum += s["_aho"]
                            covered.append(f"**{s['_com']}**")
                            if cum >= target_aho:
                                break

                        if cum >= target_aho:
                            st.success(
                                f"✅ Reduciendo {' + '.join(covered)} liberarías "
                                f"{fmt_clp(cum)}/mes — suficiente para alcanzar tu meta."
                            )
                        else:
                            st.caption(
                                f"💡 Estas reducciones cubrirían el "
                                f"{min(cum/target_aho*100, 100):.0f}% del ahorro necesario."
                            )

    if completadas:
        with st.expander(f"✅ Metas completadas ({len(completadas)})"):
            for m in completadas:
                col_c1, col_c2 = st.columns([4,1])
                col_c1.markdown(f"**✅ {m['nombre']}** — {fmt_clp(m['monto_objetivo'])}")
                if col_c2.button("Eliminar", key=f"dc_{m['id']}"):
                    eliminar_meta(m["id"])
                    st.rerun()

    st.divider()

    # Formulario nueva meta
    st.subheader("➕ Nueva meta")
    with st.form("form_meta", clear_on_submit=True):
        fm1, fm2 = st.columns(2)
        nombre_m = fm1.text_input("Nombre", placeholder="Ej: Viaje a Europa")
        monto_m  = fm2.number_input("Monto objetivo (CLP)", min_value=0, step=10_000, format="%d")
        fm3, fm4 = st.columns(2)
        fecha_m  = fm3.date_input("Fecha objetivo (opcional)", value=None, min_value=date.today())
        desc_m   = fm4.text_input("Descripción (opcional)", placeholder="Ej: Para verano 2027")
        if st.form_submit_button("Crear meta", use_container_width=True, type="primary"):
            if nombre_m and monto_m > 0:
                insertar_meta(nombre_m, monto_m,
                              str(fecha_m) if fecha_m else None,
                              desc_m or None)
                st.rerun()
            else:
                st.error("Ingresa nombre y monto objetivo.")

    # Proyección
    if not df_ahorros.empty and aho_prom > 0:
        st.divider()
        st.subheader("Proyección a 24 meses")
        meses_p = pd.date_range(pd.Timestamp.today().replace(day=1), periods=25, freq="MS")
        df_proy = pd.DataFrame({
            "mes": [m.strftime("%Y-%m") for m in meses_p],
            "acumulado": [aho_prom*i for i in range(25)],
        })
        area = (alt.Chart(df_proy)
                .mark_area(color=COLORES["azul"], opacity=0.2,
                            line={"color":COLORES["azul"],"strokeWidth":2})
                .encode(x=alt.X("mes:O", sort=None, axis=alt.Axis(labelAngle=-35, tickCount=6)),
                        y=alt.Y("acumulado:Q", title="CLP acumulado"),
                        tooltip=["mes", alt.Tooltip("acumulado:Q", title="Acumulado", format=",.0f")]))

        lineas = [{"y": m["monto_objetivo"]-m["monto_actual"], "nombre": m["nombre"]}
                  for m in pendientes if m["monto_objetivo"] > m["monto_actual"]]
        if lineas:
            df_lin = pd.DataFrame(lineas)
            reglas = (alt.Chart(df_lin).mark_rule(strokeDash=[6,3], strokeWidth=1.5, color=COLORES["naranja"])
                      .encode(y="y:Q", tooltip=["nombre", alt.Tooltip("y:Q", title="Restante", format=",.0f")]))
            textos = (alt.Chart(df_lin).mark_text(align="left", dx=4, dy=-7, fontSize=11, color=COLORES["naranja"])
                      .encode(y="y:Q", x=alt.value(0), text="nombre:N"))
            st.altair_chart((area+reglas+textos).properties(height=260,
                             title=f"Ahorro promedio: {fmt_clp(aho_prom)}/mes"),
                            width="stretch")
        else:
            st.altair_chart(area.properties(height=260), width="stretch")

        st.caption("Líneas naranjas: monto restante para cada meta activa.")

# ===========================================================================
# PÁGINA: JUBILACIÓN
# ===========================================================================

elif pagina == "🏦 Jubilación":
    st.markdown('<h2 style="margin-bottom:0.1rem">🏦 Jubilación</h2>', unsafe_allow_html=True)
    st.caption("Proyección educativa basada en supuestos simplificados · No constituye asesoría financiera")

    renta_liq_jub = int(obtener_config("renta_liquida", "0"))

    st.subheader("Tus datos")
    cj1, cj2, cj3 = st.columns(3)
    edad_g      = int(obtener_config("jub_edad", "30"))
    edad_ret_g  = int(obtener_config("jub_edad_retiro", "65"))
    ing_pct_g   = int(obtener_config("jub_ingreso_pct", "70"))
    aho_hoy_g   = int(obtener_config("jub_ahorro_previo", "0"))
    apv_mens_g  = int(obtener_config("jub_apv_mensual", "0"))
    rb_g        = int(obtener_config("jub_renta_bruta", str(renta_liq_jub)))

    edad      = cj1.number_input("Edad actual", 18, 70, edad_g, step=1)
    edad_ret  = cj2.number_input("Edad de retiro", edad + 1, 80,
                                   max(edad_ret_g, edad + 1), step=1)
    ing_pct   = cj3.number_input("Ingreso objetivo (% sueldo bruto)", 30, 100, ing_pct_g, step=5,
                                   help="¿Qué % de tu sueldo actual quieres mantener al jubilar?")

    cj4, cj5, cj6 = st.columns(3)
    renta_bruta = cj4.number_input("Sueldo bruto mensual (CLP)", 0, 50_000_000,
                                     rb_g, step=50_000, format="%d",
                                     help="Antes de AFP, salud y otros descuentos legales.")
    aho_hoy     = cj5.number_input("APV / ahorros previsionales actuales (CLP)", 0, 500_000_000,
                                     aho_hoy_g, step=100_000, format="%d")
    apv_mens    = cj6.number_input("Aporte APV mensual (CLP)", 0, 5_000_000,
                                     apv_mens_g, step=10_000, format="%d")

    if edad      != edad_g:      guardar_config("jub_edad",          str(edad))
    if edad_ret  != edad_ret_g:  guardar_config("jub_edad_retiro",   str(edad_ret))
    if ing_pct   != ing_pct_g:   guardar_config("jub_ingreso_pct",   str(ing_pct))
    if aho_hoy   != aho_hoy_g:   guardar_config("jub_ahorro_previo", str(aho_hoy))
    if apv_mens  != apv_mens_g:  guardar_config("jub_apv_mensual",   str(apv_mens))
    if renta_bruta != rb_g:      guardar_config("jub_renta_bruta",   str(renta_bruta))

    if renta_bruta > 0:
        # ── Parámetros financieros ────────────────────────────────────────
        anos_trabajo   = max(edad_ret - edad, 1)
        meses_trabajo  = anos_trabajo * 12
        anos_jubilado  = 20
        meses_jubilado = anos_jubilado * 12
        r_anual = 0.04
        r_m     = (1 + r_anual) ** (1 / 12) - 1

        cotiz_afp  = renta_bruta * 0.10
        VF_afp     = cotiz_afp * ((1 + r_m) ** meses_trabajo - 1) / r_m
        pension_afp = VF_afp * r_m / (1 - (1 + r_m) ** (-meses_jubilado))

        VF_apv     = (aho_hoy * (1 + r_m) ** meses_trabajo
                      + apv_mens * ((1 + r_m) ** meses_trabajo - 1) / r_m)
        pension_apv = VF_apv * r_m / (1 - (1 + r_m) ** (-meses_jubilado))

        ingreso_obj   = renta_bruta * ing_pct / 100
        pension_total = pension_afp + pension_apv
        brecha        = max(ingreso_obj - pension_total, 0)

        factor_apv = ((1 + r_m) ** meses_trabajo - 1) / (1 - (1 + r_m) ** (-meses_jubilado))
        apv_extra  = brecha / factor_apv if factor_apv > 0 and brecha > 0 else 0

        # APV Régimen A vs B
        UTM = 68_000
        bono_a      = min(apv_mens * 12, 6 * UTM * 12) * 0.15
        renta_imp   = renta_bruta * 12
        tasa_marg   = (0.40 if renta_imp > 310_000_000 else
                       0.35 if renta_imp > 194_000_000 else
                       0.30 if renta_imp > 130_000_000 else
                       0.25 if renta_imp > 82_000_000  else
                       0.20 if renta_imp > 52_000_000  else
                       0.15 if renta_imp > 30_000_000  else
                       0.08 if renta_imp > 13_500_000  else 0.04)
        ahorro_b    = apv_mens * tasa_marg * 12

        st.divider()

        # ── KPIs ─────────────────────────────────────────────────────────
        st.subheader("Proyección al retiro")
        k1, k2, k3, k4 = st.columns(4)
        k1.markdown(kpi_html("Ingreso objetivo", fmt_clp(ingreso_obj),
                              f"{ing_pct}% de tu sueldo bruto", "neu"),
                    unsafe_allow_html=True)
        k2.markdown(kpi_html("Pensión AFP estimada", fmt_clp(pension_afp),
                              f"{pension_afp / ingreso_obj * 100:.0f}% del objetivo", "neu"),
                    unsafe_allow_html=True)
        k3.markdown(kpi_html("Ingreso APV mensual", fmt_clp(pension_apv),
                              f"Fondo acumulado: {fmt_clp(VF_apv)}",
                              "pos" if pension_apv > 0 else "neu",
                              "v" if pension_apv > 0 else "g"),
                    unsafe_allow_html=True)
        bv = "v" if brecha == 0 else ("a" if brecha < ingreso_obj * 0.3 else "r")
        k4.markdown(kpi_html("Brecha mensual", fmt_clp(brecha),
                              "✓ Objetivo cubierto" if brecha == 0
                              else f"{brecha / ingreso_obj * 100:.0f}% del objetivo sin cubrir",
                              "pos" if brecha == 0 else "neg", bv),
                    unsafe_allow_html=True)

        st.divider()

        # ── Gráfico de acumulación ────────────────────────────────────────
        st.subheader("Acumulación estimada hasta el retiro")
        years = list(range(0, anos_trabajo + 1))
        rows_graf = []
        for y in years:
            m = y * 12
            v_afp  = cotiz_afp * ((1 + r_m) ** m - 1) / r_m if m > 0 else 0
            v_apv  = aho_hoy * (1 + r_m) ** m + (apv_mens * ((1 + r_m) ** m - 1) / r_m if m > 0 else 0)
            rows_graf.append({"Edad": edad + y, "Solo AFP": v_afp, "AFP + APV": v_afp + v_apv})

        df_graf = pd.DataFrame(rows_graf).melt("Edad", var_name="Escenario", value_name="Fondo")

        linea_ret = alt.Chart(pd.DataFrame({"x": [edad_ret]})).mark_rule(
            color=COLORES["naranja"], strokeDash=[6, 3], strokeWidth=2
        ).encode(x="x:Q", tooltip=[alt.Tooltip("x:Q", title="Edad retiro")])

        graf = (alt.Chart(df_graf).mark_line(strokeWidth=2.5)
                .encode(
                    x=alt.X("Edad:Q", title="Edad"),
                    y=alt.Y("Fondo:Q", title="CLP acumulado"),
                    color=alt.Color("Escenario:N", scale=alt.Scale(
                        domain=["Solo AFP", "AFP + APV"],
                        range=[COLORES["azul"], COLORES["verde"]])),
                    tooltip=["Edad", "Escenario",
                             alt.Tooltip("Fondo:Q", title="Fondo", format=",.0f")]
                ))

        st.altair_chart((graf + linea_ret).properties(height=300), width="stretch")
        st.caption("Línea naranja: edad de retiro · Retorno real supuesto: 4% anual")

        st.divider()

        # ── APV Régimen A vs B ────────────────────────────────────────────
        st.subheader("APV: Régimen A vs Régimen B")
        col_ra, col_rb = st.columns(2)

        with col_ra:
            with st.container(border=True):
                st.markdown("**🅰 Régimen A — Bono del Estado (15%)**")
                st.markdown(f"""
- Estado bonifica el **15%** de cada depósito APV
- Tope bonificable: **6 UTM/mes** ≈ {fmt_clp(6 * UTM)}/mes
- Bono máximo anual: **{fmt_clp(6 * UTM * 12 * 0.15)}**
- Ideal para rentas **bajas y medias** (≤ ~$2.5M bruto)
- El bono es libre de impuesto al retiro
""")
                st.metric("Tu bono estimado / año", fmt_clp(bono_a))

        with col_rb:
            with st.container(border=True):
                st.markdown(f"**🅱 Régimen B — Deducción tributaria (tasa {tasa_marg*100:.0f}%)**")
                st.markdown(f"""
- APV se descuenta de la **base imponible**
- Ahorro = aporte × tu tasa marginal ({tasa_marg*100:.0f}%)
- Máximo con beneficio: **50 UF/mes** de APV
- Ideal para rentas **altas** con tasa ≥ 23%
- Al retiro pagas impuesto sobre los fondos retirados
""")
                st.metric("Tu ahorro tributario est. / año", fmt_clp(ahorro_b))

        if apv_mens > 0:
            mejor = "A" if bono_a >= ahorro_b else "B"
            dif   = abs(bono_a - ahorro_b)
            st.info(f"💡 Con tu nivel de renta el **Régimen {mejor}** te conviene más — "
                    f"diferencia anual estimada: **{fmt_clp(dif)}**")

        st.divider()

        # ── Cierre de brecha ─────────────────────────────────────────────
        if brecha > 0:
            st.subheader("¿Cuánto APV adicional necesitas para cerrar la brecha?")
            cb1, cb2 = st.columns(2)
            cb1.markdown(kpi_html("APV adicional necesario / mes", fmt_clp(apv_extra),
                                   f"Sobre los {fmt_clp(apv_mens)}/mes ya presupuestados",
                                   "neg", "r"),
                         unsafe_allow_html=True)
            apv_total_req = apv_mens + apv_extra
            cb2.markdown(kpi_html("APV total sugerido / mes", fmt_clp(apv_total_req),
                                   f"{apv_total_req / renta_bruta * 100:.1f}% de tu sueldo bruto",
                                   "neu", "a"),
                         unsafe_allow_html=True)
            st.caption(f"Supone {anos_trabajo} años de aportes, retorno real 4% anual y renta vitalicia por {anos_jubilado} años.")

        st.divider()

        # ── Recomendaciones ───────────────────────────────────────────────
        st.subheader("Recomendaciones")
        recs_jub = []

        tasa_reemplazo = pension_afp / renta_bruta * 100
        if tasa_reemplazo < 40:
            recs_jub.append(("🔴", "Pensión AFP probable: insuficiente",
                f"La cotización obligatoria del 10% generaría ~{tasa_reemplazo:.0f}% de tu sueldo en pensión.",
                "El APV es indispensable. Empieza con el mínimo que puedas y auméntalo cada año."))
        elif tasa_reemplazo < 60:
            recs_jub.append(("🟡", f"AFP cubre ~{tasa_reemplazo:.0f}% de tu sueldo bruto",
                "Es un punto de partida pero necesitarás APV para mantener tu nivel de vida.",
                "Define un aporte APV equivalente al 5-10% adicional de tu sueldo bruto."))
        else:
            recs_jub.append(("🟢", f"AFP estimada: {tasa_reemplazo:.0f}% de tu sueldo",
                "La acumulación luce razonable; el APV te dará el margen extra para imprevistos.",
                "Mantén el APV como colchón y evalúa Régimen A para el bono estatal."))

        if anos_trabajo < 10:
            recs_jub.append(("🔴", f"Solo {anos_trabajo} años al retiro — urgencia alta",
                "El interés compuesto no tiene tiempo de trabajar. Cada mes importa mucho más.",
                "Prioriza APV o depósito convenido con tu empleador inmediatamente."))
        elif anos_trabajo < 25:
            recs_jub.append(("🟡", f"{anos_trabajo} años de cotización restantes",
                "Tiempo suficiente si actúas hoy. Esperar 5 años más puede costar decenas de millones.",
                "Elige fondo B en AFP y automatiza el aporte APV mensual."))
        else:
            recs_jub.append(("🟢", f"{anos_trabajo} años de horizonte — interés compuesto a tu favor",
                "Empezar temprano es el mayor multiplicador de riqueza a largo plazo.",
                "Mantén fondo A o B en AFP y automatiza el APV; revisa y ajusta cada 5 años."))

        if apv_mens == 0:
            recs_jub.append(("🔴", "Sin aporte APV registrado",
                "La AFP sola raramente cubre el nivel de vida previo al retiro en Chile.",
                f"Abre APV hoy desde {fmt_clp(renta_bruta * 0.03)}/mes (3% de tu bruto) y auméntalo gradualmente."))

        if edad < 35:
            recs_jub.append(("🟢", "Fondo A o B en AFP — aprovecha el horizonte largo",
                "Con 30+ años al retiro, los fondos de renta variable históricamente superan a los conservadores.",
                "Cambia a fondo C a los 50 y a D/E al acercarte al retiro."))
        elif edad < 50:
            recs_jub.append(("🟡", "Evalúa fondo B o C según tu tolerancia al riesgo",
                "Horizonte intermedio: bajar exposición a renta variable reduce volatilidad.",
                "Mantén B hasta los 55 y luego transición gradual a C o D."))
        else:
            recs_jub.append(("🟡", "Protege lo acumulado — fondo C o D en AFP",
                "Con poco tiempo al retiro, la estabilidad es prioritaria sobre la rentabilidad.",
                "Consulta a un asesor previsional inscrito en la CMF."))

        recs_jub.append(("🟢", "Consulta el Depósito Convenido con tu empleador",
            "Tu empleador puede depositar directamente en tu cuenta AFP. Es exento hasta 900 UF/año.",
            "Negocia que parte de tu compensación vaya como depósito convenido — es libre de impuesto."))

        for emoji, titulo, texto, accion in recs_jub:
            st.markdown(rec_html(emoji, titulo, texto, accion), unsafe_allow_html=True)

        st.divider()
        st.caption(
            "⚠️ Proyección educativa con supuestos simplificados: retorno real 4% anual, renta vitalicia a 20 años, "
            "cotización constante al 10%. Los resultados reales dependen de rentabilidad real de los fondos AFP, "
            "inflación, lagunas previsionales y cambios regulatorios. "
            "Consulta a un asesor previsional certificado por la CMF antes de tomar decisiones."
        )

    else:
        st.info("Ingresa tu sueldo bruto mensual para activar la proyección de jubilación.")

# ===========================================================================
# PÁGINA: DETALLE
# ===========================================================================

elif pagina == "📋 Detalle":
    st.markdown('<h2 style="margin-bottom:0.1rem">📋 Detalle</h2>', unsafe_allow_html=True)
    st.caption("Filtros avanzados sobre todos tus movimientos importados")
    if df.empty:
        st.info("Sin datos.")
    else:
        cf1,cf2,cf3 = st.columns(3)
        meses_d = sorted(df["mes"].unique())
        tipos_d = sorted(df["tipo"].unique())
        cats_d  = sorted(df["categoria"].unique())
        mes_s  = cf1.multiselect("Mes",       meses_d, default=meses_d[-1:])
        tipo_s = cf2.multiselect("Tipo",       tipos_d, default=tipos_d)
        cat_s  = cf3.multiselect("Categoría", cats_d,  default=cats_d)

        df_f = df.copy()
        if mes_s:  df_f = df_f[df_f["mes"].isin(mes_s)]
        if tipo_s: df_f = df_f[df_f["tipo"].isin(tipo_s)]
        if cat_s:  df_f = df_f[df_f["categoria"].isin(cat_s)]

        st.caption(f"{len(df_f)} movimientos · Total: {fmt_clp(df_f['monto'].sum())}")
        st.dataframe(
            df_f[["fecha","descripcion","tipo","monto","categoria","titular"]]
            .assign(fecha=lambda d: d["fecha"].dt.strftime("%Y-%m-%d"))
            .sort_values("fecha", ascending=False)
            .rename(columns={"fecha":"Fecha","descripcion":"Descripción","tipo":"Tipo",
                              "monto":"Monto","categoria":"Categoría","titular":"Titular"}),
            hide_index=True, width="stretch",
        )

# ===========================================================================
# PÁGINA: CATEGORIZAR
# ===========================================================================

elif pagina == "🤖 Categorizar":
    st.markdown('<h2 style="margin-bottom:0.1rem">🤖 Categorizar con IA</h2>', unsafe_allow_html=True)
    st.caption("Asigna categorías automáticamente con inteligencia artificial")
    sin_cat = obtener_gastos_sin_categoria()
    if not sin_cat:
        st.success("✅ Todos los gastos están categorizados")
    else:
        st.info(f"{len(sin_cat)} gastos sin categorizar")
        if st.button("Categorizar con IA", type="primary"):
            cats_db2 = obtener_categorias()
            nombres_c = [c["nombre"] for c in cats_db2]
            descs = [g["descripcion"] for g in sin_cat]
            total = len(descs)
            prog = st.progress(0)
            estado = st.empty()
            with st.spinner(f"Categorizando {total} gastos..."):
                resultados = categorizar_lote(descs, nombres_c)
            mapa = {c["nombre"]: c["id"] for c in cats_db2}
            errores = 0
            for i,(gasto,res) in enumerate(zip(sin_cat, resultados)):
                id_c = mapa.get(res["categoria"])
                if id_c: actualizar_categoria_gasto(gasto["id"], id_c, res["fuente"])
                else: errores += 1
                prog.progress((i+1)/total)
            estado.success(f"✅ {total-errores} categorizados, {errores} sin categoría reconocida")
            st.rerun()
