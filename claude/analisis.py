import os
import time
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Configuración — detecta qué API usar según las keys disponibles
# ---------------------------------------------------------------------------

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if ANTHROPIC_API_KEY and ANTHROPIC_API_KEY != "tu_api_key_aqui":
    import anthropic
    cliente_anthropic = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    MODO_ACTIVO = "claude"
elif GEMINI_API_KEY:
    from google import genai
    cliente_gemini = genai.Client(api_key=GEMINI_API_KEY)
    MODO_ACTIVO = "gemini"
else:
    import ollama as ollama_client
    MODO_ACTIVO = "ollama"

MODO_SIMULADO = False


# ---------------------------------------------------------------------------
# Categorías de ejemplo
# ---------------------------------------------------------------------------

CATEGORIAS_EJEMPLO = [
    "Supermercado", "Restaurante", "Transporte", "Salud",
    "Entretenimiento", "Ropa", "Educación", "Servicios", "Otro"
]


# ---------------------------------------------------------------------------
# Interfaz pública
# ---------------------------------------------------------------------------

def categorizar_descripcion(descripcion: str, categorias: list[str]) -> dict:
    """Categoriza una descripción individual."""
    if MODO_ACTIVO == "claude":
        return _categorizar_con_claude(descripcion, categorias)
    elif MODO_ACTIVO == "gemini":
        return _categorizar_con_gemini(descripcion, categorias)
    return _categorizar_con_ollama(descripcion, categorias)


def categorizar_lote(descripciones: list[str], categorias: list[str]) -> list[dict]:
    """Categoriza una lista de descripciones."""
    if MODO_ACTIVO == "claude":
        return _categorizar_lote_con_claude(descripciones, categorias)
    elif MODO_ACTIVO == "gemini":
        return _categorizar_lote_con_gemini(descripciones, categorias)
    return _categorizar_lote_con_ollama(descripciones, categorias)


# ---------------------------------------------------------------------------
# Implementación Claude
# ---------------------------------------------------------------------------

def _categorizar_con_claude(descripcion: str, categorias: list[str]) -> dict:
    categorias_str = ", ".join(categorias)
    mensaje = cliente_anthropic.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=100,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Eres un asistente de finanzas personales chileno. "
                    f"Categoriza esta descripción de tarjeta de crédito.\n\n"
                    f"Descripción: {descripcion}\n"
                    f"Categorías disponibles: {categorias_str}\n\n"
                    f"Responde SOLO con el nombre exacto de la categoría, sin explicación."
                ),
            }
        ],
    )
    return {
        "descripcion": descripcion,
        "categoria": mensaje.content[0].text.strip(),
        "fuente": "claude",
    }


def _categorizar_lote_con_claude(
    descripciones: list[str], categorias: list[str]
) -> list[dict]:
    categorias_str = ", ".join(categorias)
    lista = "\n".join(f"{i+1}. {d}" for i, d in enumerate(descripciones))
    mensaje = cliente_anthropic.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Eres un asistente de finanzas personales chileno. "
                    f"Categoriza estas descripciones de tarjeta de crédito.\n\n"
                    f"Categorías disponibles: {categorias_str}\n\n"
                    f"Descripciones:\n{lista}\n\n"
                    f"Responde SOLO con una línea por descripción en formato:\n"
                    f"1. NombreCategoria\n2. NombreCategoria\netc."
                ),
            }
        ],
    )
    lineas = mensaje.content[0].text.strip().split("\n")
    return [
        {
            "descripcion": descripciones[i] if i < len(descripciones) else "",
            "categoria": linea.split(". ", 1)[-1].strip(),
            "fuente": "claude",
        }
        for i, linea in enumerate(lineas)
    ]


# ---------------------------------------------------------------------------
# Implementación Gemini
# ---------------------------------------------------------------------------

def _categorizar_con_gemini(descripcion: str, categorias: list[str]) -> dict:
    categorias_str = ", ".join(categorias)
    respuesta = cliente_gemini.models.generate_content(
        model="gemini-2.0-flash",
        contents=(
            f"Eres un asistente de finanzas personales chileno. "
            f"Categoriza esta descripción de tarjeta de crédito.\n\n"
            f"Descripción: {descripcion}\n"
            f"Categorías disponibles: {categorias_str}\n\n"
            f"Responde SOLO con el nombre exacto de la categoría, sin explicación."
        ),
    )
    return {
        "descripcion": descripcion,
        "categoria": respuesta.text.strip(),
        "fuente": "gemini",
    }


def _categorizar_lote_con_gemini(
    descripciones: list[str], categorias: list[str]
) -> list[dict]:
    categorias_str = ", ".join(categorias)
    resultados = []
    tamano_lote = 50

    for i in range(0, len(descripciones), tamano_lote):
        lote = descripciones[i:i + tamano_lote]
        lista = "\n".join(f"{j+1}. {d}" for j, d in enumerate(lote))

        respuesta = cliente_gemini.models.generate_content(
            model="gemini-2.0-flash",
            contents=(
                f"Eres un asistente de finanzas personales chileno. "
                f"Categoriza estas descripciones de tarjeta de crédito.\n\n"
                f"Categorías disponibles: {categorias_str}\n\n"
                f"Descripciones:\n{lista}\n\n"
                f"Responde SOLO con una línea por descripción en formato:\n"
                f"1. NombreCategoria\n2. NombreCategoria\netc."
            ),
        )

        lineas = respuesta.text.strip().split("\n")
        for k, linea in enumerate(lineas):
            resultados.append({
                "descripcion": lote[k] if k < len(lote) else "",
                "categoria": linea.split(". ", 1)[-1].strip(),
                "fuente": "gemini",
            })

        if i + tamano_lote < len(descripciones):
            time.sleep(3)

    return resultados


# ---------------------------------------------------------------------------
# Implementación Ollama (local)
# ---------------------------------------------------------------------------

def _limpiar_categoria(texto: str, categorias: list[str]) -> str:
    """
    Extrae el nombre exacto de la categoría desde la respuesta del modelo.
    Maneja casos donde el modelo agrega texto extra.
    """
    texto = texto.strip()
    for categoria in categorias:
        if categoria.lower() in texto.lower():
            return categoria
    return "Otro"


def _prompt_categoria(descripcion: str, categorias: list[str]) -> str:
    categorias_str = ", ".join(categorias)
    return (
        f"Eres un asistente de finanzas personales chileno. "
        f"Categoriza descripciones de tarjeta de crédito CMR Falabella.\n\n"
        f"Contexto: las descripciones suelen comenzar con 'COMPRA' seguido del comercio. "
        f"Ejemplos chilenos: LIDER/JUMBO/UNIMARC/ALVI=Supermercado, "
        f"UBER/CABIFY/COPEC=Transporte, ALIEXPRESS/MERCADO LIBRE/AMAZON=Compras Online, "
        f"NETFLIX/SPOTIFY/STEAM=Entretenimiento, FARMACIA/CLINICA=Salud.\n\n"
        f"Descripción: {descripcion}\n"
        f"Categorías disponibles: {categorias_str}\n\n"
        f"Responde SOLO con el nombre exacto de la categoría, sin explicación."
    )


def _categorizar_con_ollama(descripcion: str, categorias: list[str]) -> dict:
    respuesta = ollama_client.chat(
        model="qwen2.5:7b",
        messages=[{"role": "user", "content": _prompt_categoria(descripcion, categorias)}],
    )
    categoria = _limpiar_categoria(respuesta.message.content, categorias)
    return {
        "descripcion": descripcion,
        "categoria": categoria,
        "fuente": "ollama",
    }


def _categorizar_lote_con_ollama(
    descripciones: list[str], categorias: list[str]
) -> list[dict]:
    """
    Primero aplica reglas fijas, luego Ollama solo para lo que no matchea.
    Reduce llamadas al modelo y mejora consistencia.
    """
    from db.database import aplicar_reglas, obtener_categorias
    cats = {c["id"]: c["nombre"] for c in obtener_categorias()}
    resultados = []

    for descripcion in descripciones:
        id_categoria = aplicar_reglas(descripcion)
        if id_categoria:
            resultados.append({
                "descripcion": descripcion,
                "categoria": cats[id_categoria],
                "fuente": "regla",
            })
        else:
            resultados.append(_categorizar_con_ollama(descripcion, categorias))

    return resultados