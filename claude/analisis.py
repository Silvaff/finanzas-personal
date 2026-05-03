import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Cliente — se inicializa solo si hay API key real
# ---------------------------------------------------------------------------

API_KEY = os.getenv("ANTHROPIC_API_KEY")
MODO_SIMULADO = not API_KEY or API_KEY == "tu_api_key_aqui"

if not MODO_SIMULADO:
    import anthropic
    cliente = anthropic.Anthropic(api_key=API_KEY)


# ---------------------------------------------------------------------------
# Categorización
# ---------------------------------------------------------------------------

CATEGORIAS_EJEMPLO = [
    "Supermercado", "Restaurante", "Transporte", "Salud",
    "Entretenimiento", "Ropa", "Educación", "Servicios", "Otro"
]


def categorizar_descripcion(descripcion: str, categorias: list[str]) -> dict:
    """
    Recibe una descripción cruda del Excel CMR y retorna la categoría asignada.
    En modo simulado retorna datos de prueba sin llamar a la API.
    """
    if MODO_SIMULADO:
        return _categorizar_simulado(descripcion, categorias)
    return _categorizar_con_claude(descripcion, categorias)


def categorizar_lote(descripciones: list[str], categorias: list[str]) -> list[dict]:
    """
    Categoriza una lista de descripciones en una sola llamada a la API.
    Más eficiente que llamar una por una — reduce costo y latencia.
    """
    if MODO_SIMULADO:
        return [_categorizar_simulado(d, categorias) for d in descripciones]
    return _categorizar_lote_con_claude(descripciones, categorias)


# ---------------------------------------------------------------------------
# Implementación real (Claude API)
# ---------------------------------------------------------------------------

def _categorizar_con_claude(descripcion: str, categorias: list[str]) -> dict:
    """Llama a Claude para categorizar una sola descripción."""
    categorias_str = ", ".join(categorias)
    mensaje = cliente.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=100,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Eres un asistente de finanzas personales. "
                    f"Categoriza esta descripción de tarjeta de crédito chilena.\n\n"
                    f"Descripción: {descripcion}\n"
                    f"Categorías disponibles: {categorias_str}\n\n"
                    f"Responde SOLO con el nombre exacto de la categoría, sin explicación."
                ),
            }
        ],
    )
    categoria = mensaje.content[0].text.strip()
    return {"descripcion": descripcion, "categoria": categoria, "fuente": "claude"}


def _categorizar_lote_con_claude(
    descripciones: list[str], categorias: list[str]
) -> list[dict]:
    """Llama a Claude para categorizar múltiples descripciones a la vez."""
    categorias_str = ", ".join(categorias)
    lista = "\n".join(f"{i+1}. {d}" for i, d in enumerate(descripciones))

    mensaje = cliente.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Eres un asistente de finanzas personales. "
                    f"Categoriza estas descripciones de tarjeta de crédito chilena.\n\n"
                    f"Categorías disponibles: {categorias_str}\n\n"
                    f"Descripciones:\n{lista}\n\n"
                    f"Responde SOLO con una línea por descripción en formato:\n"
                    f"1. NombreCategoria\n2. NombreCategoria\netc."
                ),
            }
        ],
    )
    lineas = mensaje.content[0].text.strip().split("\n")
    resultados = []
    for i, linea in enumerate(lineas):
        # Elimina el número inicial: "1. Supermercado" → "Supermercado"
        categoria = linea.split(". ", 1)[-1].strip()
        resultados.append({
            "descripcion": descripciones[i] if i < len(descripciones) else "",
            "categoria": categoria,
            "fuente": "claude",
        })
    return resultados


# ---------------------------------------------------------------------------
# Implementación simulada (sin API key)
# ---------------------------------------------------------------------------

def _categorizar_simulado(descripcion: str, categorias: list[str]) -> dict:
    """
    Simula la respuesta de Claude usando palabras clave simples.
    Permite desarrollar y probar la UI sin gastar créditos de API.
    """
    desc = descripcion.lower()
    reglas_simuladas = {
        "Supermercado": ["lider", "jumbo", "unimarc", "santa isabel", "tottus"],
        "Restaurante":  ["restaurant", "sushi", "pizza", "burger", "cafe", "mcdonalds"],
        "Transporte":   ["uber", "cabify", "copec", "shell", "bencina"],
        "Salud":        ["farmacia", "clinica", "medico", "salcobrand", "cruz verde"],
        "Entretenimiento": ["cine", "spotify", "netflix", "steam"],
        "Ropa":         ["falabella", "ripley", "zara", "h&m"],
    }
    for categoria, palabras in reglas_simuladas.items():
        if any(p in desc for p in palabras):
            return {"descripcion": descripcion, "categoria": categoria, "fuente": "simulado"}

    return {"descripcion": descripcion, "categoria": "Otro", "fuente": "simulado"}