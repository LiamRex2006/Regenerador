import subprocess
import json
import os
import sys
import time
from pathlib import Path

# Directorio base del proyecto, una carpeta arriba de "generador_preguntas"
BASE_DIR = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GEN_DIR = BASE_DIR / "generador_preguntas"
CURSOS_DIR = BASE_DIR / "servidor_preguntas" / "cursos"

dificultad_map = {"facil": 1, "medio": 2, "dificil": 3}

def contar_preguntas(output_path: Path) -> int:
    if not output_path.exists() or output_path.stat().st_size == 0:
        return 0
    try:
        with open(output_path, "r", encoding="utf-8") as f:
            preguntas = json.load(f)
            return len(preguntas) if isinstance(preguntas, list) else 0
    except Exception as e:
        print(f"⚠ Error leyendo {output_path}: {e}. Se ignorará y se asumirá 0 preguntas.")
        return 0

def insertar_pregunta(preguntas_json_path: Path, pregunta: dict):
    """
    Inserta una nueva pregunta en el archivo JSON.
    """
    if preguntas_json_path.exists() and preguntas_json_path.stat().st_size > 0:
        try:
            with open(preguntas_json_path, "r", encoding="utf-8") as f:
                preguntas = json.load(f)
                if not isinstance(preguntas, list):
                    preguntas = []
        except Exception:
            preguntas = []
    else:
        preguntas = []

    preguntas.append(pregunta)

    with open(preguntas_json_path, "w", encoding="utf-8") as f:
        json.dump(preguntas, f, indent=4, ensure_ascii=False)

    return len(preguntas)

# ----------------------- generación de prompts -----------------------

def validar_y_generar_preguntas():
    """
    Escanea la estructura de cursos y lanza la generación de preguntas si faltan.
    """
    daemons_lanzados = 0
    
    for root, dirs, files in os.walk(CURSOS_DIR):
        if "curso.json" in files:
            curso_json_path = Path(root) / "curso.json"
            preguntas_json_path = Path(root) / "preguntas.json"
            
            try:
                with open(curso_json_path, "r", encoding="utf-8") as f:
                    curso_data = json.load(f)

                tema = curso_data.get("tema")
                subtema = curso_data.get("subtema")
                dificultad_texto = curso_data.get("dificultad")
                usuario = curso_data.get("usuario", "anonimo")
                dificultad_num = dificultad_map.get(str(dificultad_texto).lower())

                if not all([tema, subtema, dificultad_texto]) or dificultad_num is None:
                    print(f"✖ Archivo 'curso.json' incompleto o con dificultad inválida en {root}. Saltando.")
                    continue

                num_preguntas = contar_preguntas(preguntas_json_path)

                while num_preguntas < 10:
                    print(f"❗ Faltan preguntas en {subtema} ({num_preguntas}/10). Generando...")

                    script_path = GEN_DIR / "generar_pregunta_ollama.py"
                    try:
                        result = subprocess.run(
                            [
                                sys.executable,
                                script_path,
                                "--usuario", usuario,
                                "--tema", tema,
                                "--subtema", subtema,
                                "--dificultad", str(dificultad_num),
                            ],
                            capture_output=True,
                            text=True,
                            cwd=GEN_DIR,
                            check=True  # si falla, lanza excepción
                        )

                        stdout_clean = result.stdout.strip()
                        pregunta_nueva = json.loads(stdout_clean)

                        if not all(k in pregunta_nueva for k in ["pregunta", "opciones", "respuesta", "explicacion", "dificultad"]):
                            print("✖ Error: la pregunta generada no tiene la estructura esperada.")
                            print("Salida recibida:\n", stdout_clean)
                            break

                        num_preguntas = insertar_pregunta(preguntas_json_path, pregunta_nueva)
                        daemons_lanzados += 1
                        print(f"✔ Pregunta añadida. Pool actual: {num_preguntas}/10 en {preguntas_json_path}")

                    except subprocess.CalledProcessError as e:
                        print(f"✖ Error ejecutando el generador en {subtema}. Código: {e.returncode}")
                        print("STDERR:\n", e.stderr.strip())
                        break
                    except json.JSONDecodeError as e:
                        print(f"✖ Error: la salida no es JSON válido. {e}")
                        print("Salida recibida:\n", result.stdout.strip())
                        break

            except Exception as e:
                print(f"✖ Error al procesar {curso_json_path}: {e}")

    return daemons_lanzados

def loop_servidor(intervalo=60):
    """
    Mantiene el proceso vivo, revisando cada cierto tiempo.
    """
    print("🟢 Servidor de generación iniciado. Escaneando continuamente...")
    while True:
        lanzados = validar_y_generar_preguntas()
        if lanzados > 0:
            print(f"✅ Generación completada. Se añadieron {lanzados} preguntas nuevas.")
        else:
            print("👌 Todo en orden. No faltan preguntas.")
        
        print(f"⏳ Esperando {intervalo} segundos antes de la próxima revisión...\n")
        time.sleep(intervalo)

if __name__ == "__main__":
    loop_servidor(intervalo=2)  # ajusta el intervalo a lo que necesites
