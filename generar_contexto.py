#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Flujo:
1. Lee un archivo JSON desde resumenes/ (con 'prompt_estudio').
2. Usa Ollama para generar un artículo estilo Wikipedia.
3. Crea un archivo en contexto/ que contenga SOLO {"contenido_estudio": "..."}.
4. Elimina todos los archivos de resumenes/ una vez creado el archivo en contexto/.
"""

import argparse
import json
import os
import sys
import urllib.request
import shutil

DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

RESUMENES_DIR = "resumenes"
CONTEXT_DIR = "contexto"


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


def generar_contenido(prompt: str, model: str, base_url: str, temperature: float) -> str:
    url = base_url.rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": temperature},
        "messages": [
            {"role": "system", "content": "Eres un redactor educativo experto en programación."},
            {"role": "user", "content": prompt},
        ],
    }
    resp = post_json(url, payload)
    content = resp.get("message", {}).get("content") or resp.get("content") or resp.get("response")
    if not content:
        raise RuntimeError(f"No se encontró contenido en la respuesta: {resp}")
    return content.strip()


def borrar_resumenes():
    if os.path.exists(RESUMENES_DIR):
        for archivo in os.listdir(RESUMENES_DIR):
            ruta = os.path.join(RESUMENES_DIR, archivo)
            try:
                if os.path.isfile(ruta) or os.path.islink(ruta):
                    os.remove(ruta)
                elif os.path.isdir(ruta):
                    shutil.rmtree(ruta)
            except Exception as e:
                print(f"✖ Error al borrar {ruta}: {e}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Generar archivo de contexto desde resumen")
    parser.add_argument("--input", required=True, help="Ruta al archivo en 'resumenes/'")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Modelo de Ollama")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Base URL de Ollama")
    parser.add_argument("--temperature", type=float, default=0.7, help="Temperatura de muestreo")
    args = parser.parse_args()

    os.makedirs(CONTEXT_DIR, exist_ok=True)

    # Leer archivo en resumenes/
    try:
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"✖ Error al leer {args.input}: {e}", file=sys.stderr)
        sys.exit(1)

    if "prompt_estudio" not in data:
        print("✖ El archivo no contiene 'prompt_estudio'", file=sys.stderr)
        sys.exit(1)

    # Generar artículo estilo Wikipedia
    try:
        contenido = generar_contenido(
            data["prompt_estudio"],
            args.model,
            args.base_url,
            args.temperature,
        )
    except Exception as e:
        print(f"✖ Error al generar contenido: {e}", file=sys.stderr)
        sys.exit(1)

    # Crear nuevo JSON SOLO con contenido_estudio
    new_data = {"contenido_estudio": contenido}

    # Nombre de salida en contexto/
    base_name = os.path.basename(args.input)
    out_file = os.path.join(CONTEXT_DIR, base_name)

    try:
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(new_data, f, ensure_ascii=False, indent=2)
        print(f"✔ Archivo generado en {out_file}")
    except Exception as e:
        print(f"✖ Error al escribir {out_file}: {e}", file=sys.stderr)
        sys.exit(1)

    # Borrar contenido de resumenes/
    borrar_resumenes()
    print(f"✔ Carpeta '{RESUMENES_DIR}' limpiada")


if __name__ == "__main__":
    main()
