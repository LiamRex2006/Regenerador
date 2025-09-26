"""
Genera una única pregunta de selección múltiple usando Ollama.
Devuelve la pregunta como JSON en stdout (no guarda en archivos).
"""

import argparse
import json
import os
import re
import sys
import urllib.request

DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

# ----------------------- utilidades -----------------------

def dificultad_label(value: int) -> str:
    mapping = {1: "facil", 2: "medio", 3: "dificil"}
    if value not in mapping:
        raise ValueError("La dificultad debe ser 1 (fácil), 2 (medio) o 3 (difícil).")
    return mapping[value]

def post_json(url: str, payload: dict, timeout: int = 120) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)

def extract_json_block(text: str) -> str:
    """Extrae un bloque JSON válido de un texto, aunque haya ruido alrededor."""
    # Bloque entre ```json ... ```
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fenced:
        return fenced.group(1)

    # Primeras llaves
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = text[start:end + 1]
        try:
            json.loads(candidate)
            return candidate
        except Exception:
            pass

    return text.strip()

def sanitize_json(text: str) -> dict:
    """Intenta parsear JSON robusto desde texto."""
    try:
        return json.loads(text)
    except Exception:
        bloque = extract_json_block(text)
        return json.loads(bloque)

def validar_estructura(obj: dict, dificultad_texto: str) -> None:
    for key in ("pregunta", "opciones", "respuesta", "dificultad", "explicacion"):
        if key not in obj:
            raise ValueError(f"Falta la clave obligatoria '{key}' en el JSON.")
    if obj["respuesta"] not in ("A", "B", "C", "D"):
        raise ValueError("Respuesta inválida")
    obj["dificultad"] = dificultad_texto  # Forzar consistencia

# ----------------------- prompts -----------------------

def construir_prompt(tema: str, subtema: str, dificultad_texto: str) -> str:
    system_msg = (
        "Eres un generador de ítems de evaluación para educación técnica.\n"
        "Responde ÚNICAMENTE en formato JSON válido.\n"
        "Estructura requerida:\n"
        "{\n"
        '   \"pregunta\": string,\n'
        '   \"opciones\": { \"A\": string, \"B\": string, \"C\": string, \"D\": string },\n'
        '   \"respuesta\": \"A\" | \"B\" | \"C\" | \"D\",\n'
        '   \"explicacion\": string,\n'
        '   \"dificultad\": \"facil\" | \"medio\" | \"dificil\"\n'
        "}\n"
        "- Incluye SIEMPRE una clave 'explicacion' que diga explícitamente cuál es la respuesta correcta y por qué.\n"
    )

    user_msg = (
        "Crea una pregunta de selección múltiple con cuatro opciones relacionadas con un subtema.\n"
        f"- tema general: \"{tema}\"\n"
        f"- subtema: \"{subtema}\"\n"
        f"- dificultad: \"{dificultad_texto}\"\n\n"
        "Devuelve únicamente el JSON con las claves: pregunta, opciones, respuesta, explicacion, dificultad."
    )

    return f"{system_msg}\n\n{user_msg}"

# ----------------------- main -----------------------

def main():
    parser = argparse.ArgumentParser(description="Generador de preguntas con Ollama")
    parser.add_argument("--usuario", required=True, help="Usuario con sesión activa")
    parser.add_argument("--tema", required=True, help="Tema general de las preguntas")
    parser.add_argument("--subtema", required=True, help="Subtema específico")
    parser.add_argument("-d", "--dificultad", type=int, choices=[1, 2, 3], required=True, help="Nivel de dificultad")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Modelo de Ollama")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Base URL de Ollama")
    parser.add_argument("--temperature", type=float, default=0.7, help="Temperatura de muestreo")
    parser.add_argument("--threads", type=int, default=8, help="Número de hilos (optimización CPU)")
    parser.add_argument("--ctx", type=int, default=1024, help="Tamaño de contexto (más bajo = más rápido)")
    args = parser.parse_args()

    dif_txt = dificultad_label(args.dificultad)
    url = args.base_url.rstrip("/") + "/api/generate"

    try:
        # Prompt plano en vez de messages
        prompt_text = construir_prompt(args.tema, args.subtema, dif_txt)

        payload = {
            "model": args.model,
            "prompt": prompt_text,
            "stream": False,
            "options": {
                "temperature": args.temperature,
                "num_threads": args.threads,
                "num_ctx": args.ctx,
            },
        }

        resp = post_json(url, payload)

        # Ollama puede responder en distintos campos
        content = (
            resp.get("response")
            or resp.get("message", {}).get("content")
            or resp.get("content")
        )
        if not content:
            raise RuntimeError(f"No se encontró contenido en la respuesta: {resp}")

        # Limpiar y validar JSON
        obj = sanitize_json(content)
        validar_estructura(obj, dif_txt)

        # Salida limpia
        print(json.dumps(obj, ensure_ascii=False))

    except Exception as e:
        print(f"✖ Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
