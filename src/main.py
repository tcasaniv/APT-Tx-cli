#!/usr/bin/env python3
import os
import sys
import time
import argparse
import platform
import subprocess
import shutil
import requests
from utils import preprocesar_img_to_APT, apt_encoder, modulate_APT_img_to_audio
from history_manager import HistoryManager

VERSION_APP = "v1.0.1"
APP_NAME = "APT-Tx-cli"
APP_FILES_DIR_NAME = "APT-Tx_Files"

# Mapping CLI mode keys to GNU Radio python scripts
SCRIPTS_MAP = {
    "simulate": "simulate_sdr.py",
    "simulate-no-audio": "simulate_sdr_no_audio.py",
    "hackrf": "transmit_hackrf.py",
    "bladerf": "transmit_bladerf.py",
    "limesdr": "transmit_limesdr.py",
    "pluto": "transmit_pluto.py",
    "usrp": "transmit_usrp.py"
}

# ANSI colors for beautiful terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def color_print(color, text, end="\n"):
    print(f"{color}{text}{Colors.END}", end=end)

def get_app_files_dir(custom_path=None):
    """Obtains the directory for saving files, using custom path if provided, otherwise default."""
    if custom_path:
        os.makedirs(custom_path, exist_ok=True)
        return os.path.abspath(custom_path)
    
    if platform.system() == "Windows":
        base_path = os.path.join(os.environ.get('USERPROFILE', 'C:\\'), 'Documents')
    else:
        base_path = os.path.expanduser("~")
    
    app_dir = os.path.join(base_path, APP_FILES_DIR_NAME)
    os.makedirs(app_dir, exist_ok=True)
    return app_dir

def get_scripts_dir():
    """Obtains scripts directory absolute path."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    scripts_dir = os.path.join(base_dir, "scripts")
    return scripts_dir

def handle_image_source(src, output_dir, tag):
    """Processes image source (URL or local path) and copies/downloads it to the output directory."""
    if not src:
        return None

    filename_base = f"source_img_{tag.lower()}_{int(time.time())}"
    
    # If URL
    if src.startswith(("http://", "https://")):
        color_print(Colors.CYAN, f"[*] Descargando Imagen {tag} desde URL: {src}")
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            response = requests.get(src, headers=headers, stream=True, timeout=15)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '')
            ext = ".jpg"
            if 'png' in content_type:
                ext = ".png"
            elif 'bmp' in content_type:
                ext = ".bmp"
            
            output_path = os.path.join(output_dir, f"{filename_base}{ext}")
            with open(output_path, 'wb') as f:
                shutil.copyfileobj(response.raw, f)
            
            color_print(Colors.GREEN, f"[+] Imagen {tag} descargada con éxito: {os.path.basename(output_path)}")
            return output_path
        except Exception as e:
            color_print(Colors.FAIL, f"[-] Error descargando Imagen {tag} de URL: {e}")
            return None
    
    # If local path
    else:
        if not os.path.exists(src):
            color_print(Colors.FAIL, f"[-] Error: La ruta local especificada para la Imagen {tag} no existe: {src}")
            return None
        
        ext = os.path.splitext(src)[1] or ".png"
        output_path = os.path.join(output_dir, f"{filename_base}{ext}")
        try:
            shutil.copy(src, output_path)
            color_print(Colors.GREEN, f"[+] Imagen {tag} copiada con éxito: {os.path.basename(output_path)}")
            return output_path
        except Exception as e:
            color_print(Colors.FAIL, f"[-] Error copiando Imagen {tag}: {e}")
            return None

def build_sdr_command(wav_path, script_filename, freq, samp_rate, python_interpreter=None):
    """Builds the exact command to run the GNU Radio script."""
    scripts_dir = get_scripts_dir()
    script_full_path = os.path.join(scripts_dir, script_filename)
    
    if not os.path.exists(script_full_path):
        return None, f"El script {script_filename} no existe en la carpeta {scripts_dir}"
    
    # Choose python interpreter: use provided path or fallback to platform-specific system Python
    if not python_interpreter:
        if platform.system() == 'Windows':
            python_interpreter = "C:\\ProgramData\\radioconda\\python.exe"
        elif platform.system() == 'Darwin':  # macOS
            python_interpreter = "/opt/homebrew/opt/python3/bin/python3"
        else: # Linux and others
            python_interpreter = "/usr/bin/python3"
            
    command_list = [
        python_interpreter,
        "-u", script_full_path,
        "--freq-sdr", str(freq),
        "--samp-rate-sdr", str(samp_rate)
    ]
    
    if wav_path and os.path.exists(wav_path):
        command_list.extend(["--wavfile", wav_path])
    else:
        command_list.extend(["--wavfile", "apt_generated_audio.wav"])
        
    return command_list, " ".join(command_list)

def execute_transmission(command_list, cmd_str, script_filename):
    """Executes the GNU Radio transmission script subprocess."""
    color_print(Colors.HEADER, f"\n|-------- Transmisión SDR --------|")
    color_print(Colors.CYAN, f"Ejecutando comando:\n{cmd_str}\n")
    
    env = os.environ.copy()
    # Configure paths for radioconda on Windows if necessary
    if platform.system() == "Windows" and "radioconda" in command_list[0].lower():
        conda_base = os.path.dirname(command_list[0])
        new_paths = [conda_base, os.path.join(conda_base, "Scripts"), os.path.join(conda_base, "Library", "bin")]
        env["PATH"] = os.pathsep.join(new_paths) + os.pathsep + env.get("PATH", "")
        env["CONDA_PREFIX"] = conda_base
        
    try:
        process = subprocess.Popen(command_list, env=env)
        color_print(Colors.WARNING, f"[*] Presione CTRL+C en cualquier momento para detener la transmisión.")
        process.wait()
        
        if process.returncode == 0:
            color_print(Colors.GREEN, f"[+] Script '{script_filename}' ejecutado exitosamente.")
            return True
        else:
            color_print(Colors.FAIL, f"[-] Script '{script_filename}' finalizó con código de error {process.returncode}.")
            return False
    except KeyboardInterrupt:
        color_print(Colors.WARNING, f"\n[!] Transmisión cancelada por el usuario.")
        try:
            process.terminate()
        except:
            pass
        return False
    except Exception as e:
        color_print(Colors.FAIL, f"[-] Error ejecutando script GNU Radio: {e}")
        return False

def run_pipeline(img_a_src, img_b_src, freq, samp_rate, mode, output_dir_path, no_transmit, sdr_python=None):
    """Runs the complete automation pipeline."""
    color_print(Colors.BOLD + Colors.HEADER, f"=== Iniciando Pipeline de APT-Tx (Modo Automatizado) ===")
    
    output_dir = get_app_files_dir(output_dir_path)
    color_print(Colors.BLUE, f"Carpeta de salida: {output_dir}\n")
    
    # 1. Image preparation
    img_a_local = handle_image_source(img_a_src, output_dir, "A")
    img_b_local = handle_image_source(img_b_src, output_dir, "B")
    
    if not img_a_local or not img_b_local:
        color_print(Colors.FAIL, "[-] Error: No se pudieron preparar las imágenes origen A y B. Abortando.")
        return False
    
    # 2. Preprocess
    preproc_a_path = os.path.join(output_dir, f"preprocessed_img_A_{int(time.time())}.png")
    preproc_b_path = os.path.join(output_dir, f"preprocessed_img_B_{int(time.time())}.png")
    
    metrics_pre_a = preprocesar_img_to_APT(img_a_local, preproc_a_path, "A")
    metrics_pre_b = preprocesar_img_to_APT(img_b_local, preproc_b_path, "B")
    
    if not metrics_pre_a or not metrics_pre_b:
        color_print(Colors.FAIL, "[-] Error durante el preprocesamiento de imágenes. Abortando.")
        return False
    
    # 3. APT Encode
    apt_img_path = os.path.join(output_dir, f"apt_encoded_image_{int(time.time())}.png")
    metrics_apt = apt_encoder(preproc_a_path, preproc_b_path, apt_img_path)
    
    if not metrics_apt:
        color_print(Colors.FAIL, "[-] Error durante la codificación APT. Abortando.")
        return False
    
    # 4. Modulate to Audio
    wav_path = os.path.join(output_dir, f"apt_generated_audio_{int(time.time())}.wav")
    metrics_wav = modulate_APT_img_to_audio(apt_img_path, wav_path)
    
    if not metrics_wav:
        color_print(Colors.FAIL, "[-] Error durante la modulación a audio WAV. Abortando.")
        return False
        
    color_print(Colors.GREEN + Colors.BOLD, f"\n[+] Proceso completado exitosamente.")
    color_print(Colors.GREEN, f"-> Imagen APT: {apt_img_path}")
    color_print(Colors.GREEN, f"-> Audio WAV: {wav_path}")
    
    # History integration
    history_file = os.path.join(output_dir, "history.json")
    history_manager = HistoryManager(history_file)
    
    # Resolve scripts names for history
    script_display_name = f"CLI - {mode}"
    history_manager.add_entry(
        source_a=img_a_local,
        source_b=img_b_local,
        preprocessed_a=preproc_a_path,
        preprocessed_b=preproc_b_path,
        apt_image=apt_img_path,
        wav_audio=wav_path,
        sdr_script=script_display_name,
        sdr_freq=f"{freq}M",
        sdr_samp_rate=f"{samp_rate}M",
        metrics={
            "preprocessed_a": metrics_pre_a,
            "preprocessed_b": metrics_pre_b,
            "apt_encoding": metrics_apt,
            "audio_generation": metrics_wav
        }
    )
    
    # 5. Transmit
    if not no_transmit:
        script_filename = SCRIPTS_MAP.get(mode)
        if not script_filename:
            color_print(Colors.FAIL, f"[-] Modo de transmisión desconocido: {mode}")
            return False
            
        cmd_list, cmd_str = build_sdr_command(wav_path, script_filename, f"{freq}M", f"{samp_rate}M", sdr_python)
        if not cmd_list:
            color_print(Colors.FAIL, f"[-] Error construyendo comando: {cmd_str}")
            return False
            
        execute_transmission(cmd_list, cmd_str, script_filename)
    else:
        color_print(Colors.WARNING, "[!] Transmisión omitida (--no-transmit).")
        
    return True

def run_interactive_wizard():
    """Runs the step-by-step interactive CLI wizard."""
    # Print cool header
    color_print(Colors.HEADER + Colors.BOLD, """
   █████╗ ██████╗ ████████╗     ████████╗██╗  ██╗      ██████╗██╗     ██╗
  ██╔══██╗██╔══██╗╚══██╔══╝     ╚══██╔══╝╚██╗██╔╝     ██╔════╝██║     ██║
  ███████║██████╔╝   ██║   ████╗   ██║    ╚███╔╝ ████╗██║     ██║     ██║
  ██╔══██║██╔═══╝    ██║   ╚═══╝   ██║    ██╔██╗ ╚═══╝██║     ██║     ██║
  ██║  ██║██║        ██║           ██║   ██╔╝ ██╗     ╚██████╗███████╗██║
  ╚═╝  ╚═╝╚═╝        ╚═╝           ╚═╝   ╚═╝  ╚═╝      ╚═════╝╚══════╝╚═╝
    """)
    color_print(Colors.CYAN + Colors.BOLD, "=== Asistente Interactivo de APT-Tx (Consola) ===")
    color_print(Colors.BLUE, "Este asistente le guiará paso a paso para procesar y transmitir sus imágenes.\n")
    
    output_dir = get_app_files_dir()
    color_print(Colors.BLUE, f"Directorio de archivos: {output_dir}\n")
    
    # Input helper
    def get_choice(prompt, options, default=1):
        for idx, opt in enumerate(options, 1):
            print(f"  {idx}. {opt}")
        while True:
            val = input(f"{prompt} [Por defecto {default}]: ").strip()
            if not val:
                return default
            try:
                choice = int(val)
                if 1 <= choice <= len(options):
                    return choice
                else:
                    color_print(Colors.WARNING, f"[!] Por favor, elija un número entre 1 y {len(options)}")
            except ValueError:
                color_print(Colors.WARNING, f"[!] Entrada no válida. Ingrese un número.")

    def get_text_input(prompt, default=""):
        val = input(f"{prompt} [{default}]: ").strip()
        return val if val else default

    # Step 1: Image A
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 1: Configurar Imagen A ---")
    img_a_options = [
        "Ruta a archivo local",
        "URL de imagen en internet",
        "Usar URL de prueba por defecto (Imagen Azul)"
    ]
    img_a_choice = get_choice("Seleccione origen de la Imagen A", img_a_options, 3)
    
    img_a_src = ""
    if img_a_choice == 1:
        while not img_a_src:
            img_a_src = get_text_input("Ingrese la ruta del archivo local para Imagen A").strip()
            if not os.path.exists(img_a_src):
                color_print(Colors.FAIL, "[!] El archivo especificado no existe.")
                img_a_src = ""
    elif img_a_choice == 2:
        while not img_a_src.startswith(("http://", "https://")):
            img_a_src = get_text_input("Ingrese la URL para Imagen A").strip()
            if not img_a_src.startswith(("http://", "https://")):
                color_print(Colors.FAIL, "[!] URL no válida (debe empezar con http:// o https://)")
    else:
        img_a_src = "https://upload.wikimedia.org/wikipedia/commons/4/47/PNG_transparency_demonstration_1.png"
        color_print(Colors.BLUE, f"Usando: {img_a_src}")

    # Step 2: Image B
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 2: Configurar Imagen B ---")
    img_b_options = [
        "Ruta a archivo local",
        "URL de imagen en internet",
        "Usar URL de prueba por defecto (Imagen Verde)"
    ]
    img_b_choice = get_choice("Seleccione origen de la Imagen B", img_b_options, 3)
    
    img_b_src = ""
    if img_b_choice == 1:
        while not img_b_src:
            img_b_src = get_text_input("Ingrese la ruta del archivo local para Imagen B").strip()
            if not os.path.exists(img_b_src):
                color_print(Colors.FAIL, "[!] El archivo especificado no existe.")
                img_b_src = ""
    elif img_b_choice == 2:
        while not img_b_src.startswith(("http://", "https://")):
            img_b_src = get_text_input("Ingrese la URL para Imagen B").strip()
            if not img_b_src.startswith(("http://", "https://")):
                color_print(Colors.FAIL, "[!] URL no válida (debe empezar con http:// o https://)")
    else:
        img_b_src = "https://upload.wikimedia.org/wikipedia/commons/5/57/NOAA_19_APT_Image.jpg"
        color_print(Colors.BLUE, f"Usando: {img_b_src}")

    # Preparar imágenes
    color_print(Colors.WARNING, "\n[*] Preparando y descargando imágenes si es necesario...")
    img_a_local = handle_image_source(img_a_src, output_dir, "A")
    img_b_local = handle_image_source(img_b_src, output_dir, "B")
    
    if not img_a_local or not img_b_local:
        color_print(Colors.FAIL, "\n[-] Error: Falló la preparación de imágenes. Terminando asistente.")
        return

    # Step 3: Preprocess
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 3: Preprocesamiento de Imágenes ---")
    color_print(Colors.BLUE, "Convirtiendo a escala de grises y reescalando a 909 píxeles de ancho...")
    preproc_a_path = os.path.join(output_dir, f"preprocessed_img_A_{int(time.time())}.png")
    preproc_b_path = os.path.join(output_dir, f"preprocessed_img_B_{int(time.time())}.png")
    
    metrics_pre_a = preprocesar_img_to_APT(img_a_local, preproc_a_path, "A")
    metrics_pre_b = preprocesar_img_to_APT(img_b_local, preproc_b_path, "B")
    
    if not metrics_pre_a or not metrics_pre_b:
        color_print(Colors.FAIL, "\n[-] Error: Falló el preprocesamiento de imágenes. Terminando asistente.")
        return

    # Step 4: APT Encoding
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 4: Codificación en formato APT (Matriz de Píxeles) ---")
    color_print(Colors.BLUE, "Insertando palabras de sincronización, telemetría y marcadores de minutos...")
    apt_img_path = os.path.join(output_dir, f"apt_encoded_image_{int(time.time())}.png")
    metrics_apt = apt_encoder(preproc_a_path, preproc_b_path, apt_img_path)
    
    if not metrics_apt:
        color_print(Colors.FAIL, "\n[-] Error: Falló la codificación APT. Terminando asistente.")
        return

    # Step 5: Modulate to Audio
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 5: Modulación a Audio WAV (2400Hz AM) ---")
    color_print(Colors.BLUE, "Generando señal portadora FM/SDR (0.5s por línea)...")
    wav_path = os.path.join(output_dir, f"apt_generated_audio_{int(time.time())}.wav")
    metrics_wav = modulate_APT_img_to_audio(apt_img_path, wav_path)
    
    if not metrics_wav:
        color_print(Colors.FAIL, "\n[-] Error: Falló la modulación de audio. Terminando asistente.")
        return

    color_print(Colors.GREEN + Colors.BOLD, f"\n[+] Generación completa exitosamente!")
    color_print(Colors.GREEN, f"  - Imagen APT: {apt_img_path}")
    color_print(Colors.GREEN, f"  - Audio WAV:  {wav_path}")

    # Save to history
    history_file = os.path.join(output_dir, "history.json")
    history_manager = HistoryManager(history_file)
    history_manager.add_entry(
        source_a=img_a_local,
        source_b=img_b_local,
        preprocessed_a=preproc_a_path,
        preprocessed_b=preproc_b_path,
        apt_image=apt_img_path,
        wav_audio=wav_path,
        sdr_script="Wizard interactivo CLI",
        sdr_freq="N/A",
        sdr_samp_rate="N/A",
        metrics={
            "preprocessed_a": metrics_pre_a,
            "preprocessed_b": metrics_pre_b,
            "apt_encoding": metrics_apt,
            "audio_generation": metrics_wav
        }
    )

    # Step 6: SDR Transmission Options
    color_print(Colors.BOLD + Colors.CYAN, "\n--- Paso 6: Transmisión SDR / Simulación ---")
    want_transmit = get_text_input("¿Desea realizar la simulación/transmisión SDR ahora mismo? (s/n)", "s").lower().strip()
    
    if want_transmit.startswith('s'):
        modes_list = list(SCRIPTS_MAP.keys())
        modes_labels = [
            "Simulación (sin SDR | audio y espectro en pantalla)",
            "Simulación (sin SDR | sin audio)",
            "HackRF (Transmisión Real)",
            "bladeRF (Transmisión Real)",
            "LimeSDR (Transmisión Real)",
            "PlutoSDR (Transmisión Real)",
            "USRP (Transmisión Real)"
        ]
        
        mode_choice = get_choice("Seleccione dispositivo de transmisión/simulación", modes_labels, 1)
        selected_mode_key = modes_list[mode_choice - 1]
        selected_script = SCRIPTS_MAP[selected_mode_key]
        
        freq = get_text_input("Ingrese Frecuencia de transmisión en MHz (por ejemplo: 137.5)", "137.5")
        samp_rate = get_text_input("Ingrese Frecuencia de muestreo SDR en MSps (por ejemplo: 2.4)", "2.4")
        
        # Determine default platform-specific Python path
        if platform.system() == 'Windows':
            default_py = "C:\\ProgramData\\radioconda\\python.exe"
        elif platform.system() == 'Darwin':
            default_py = "/opt/homebrew/opt/python3/bin/python3"
        else:
            default_py = "/usr/bin/python3"
            
        sdr_py = get_text_input("Ingrese la ruta al intérprete Python de GNU Radio/SDR", default_py)
        
        # Build command
        cmd_list, cmd_str = build_sdr_command(wav_path, selected_script, f"{freq}M", f"{samp_rate}M", sdr_py)
        
        if not cmd_list:
            color_print(Colors.FAIL, f"[-] Error construyendo el comando: {cmd_str}")
        else:
            execute_transmission(cmd_list, cmd_str, selected_script)
    else:
        color_print(Colors.WARNING, "\n[!] Transmisión cancelada. Puede copiar su archivo WAV para usarlo después.")
        
    color_print(Colors.GREEN + Colors.BOLD, "\n=== ¡Gracias por usar el Asistente Interactivo de APT-Tx! ===")

def handle_history_command(action, output_dir_path):
    """Processes historical run metadata commands."""
    output_dir = get_app_files_dir(output_dir_path)
    history_file = os.path.join(output_dir, "history.json")
    history_manager = HistoryManager(history_file)
    entries = history_manager.get_history()
    
    if action == "list":
        color_print(Colors.BOLD + Colors.HEADER, f"\n=== Historial de Ejecución ({len(entries)} registros) ===")
        if not entries:
            print("El historial está vacío.")
            return
            
        for idx, entry in enumerate(entries, 1):
            color_print(Colors.BOLD + Colors.BLUE, f"\n[{idx}] Timestamp: {entry['timestamp']}")
            print(f"  * Evento/Script: {entry.get('sdr_script')}")
            print(f"  * Parámetros: Freq={entry.get('sdr_freq')}, SampRate={entry.get('sdr_samp_rate')}")
            print(f"  * Orig A: {entry.get('source_a')}")
            print(f"  * Orig B: {entry.get('source_b')}")
            print(f"  * APT Img: {entry.get('apt_image')}")
            print(f"  * Audio WAV: {entry.get('wav_audio')}")
            
    elif action == "clear":
        confirm = input("¿Está seguro de que desea borrar TODO el historial? (s/n): ").strip().lower()
        if confirm.startswith('s'):
            history_manager.clear_history()
            color_print(Colors.GREEN, "[+] Historial vaciado correctamente.")
        else:
            color_print(Colors.WARNING, "[!] Acción cancelada.")
            
    elif action == "export-csv":
        file_path = os.path.join(output_dir, f"history_export_{int(time.time())}.csv")
        if history_manager.export_as_csv(file_path):
            color_print(Colors.GREEN, f"[+] Historial exportado a CSV exitosamente: {file_path}")
        else:
            color_print(Colors.FAIL, "[-] Error exportando historial o historial vacío.")
            
    elif action == "export-md":
        md_text = history_manager.export_as_markdown()
        file_path = os.path.join(output_dir, f"history_export_{int(time.time())}.md")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(md_text)
            color_print(Colors.GREEN, f"[+] Historial exportado a Markdown exitosamente: {file_path}")
        except Exception as e:
            color_print(Colors.FAIL, f"[-] Error exportando a Markdown: {e}")

def main():
    parser = argparse.ArgumentParser(
        description="APT-Tx-cli: Transmite tus imágenes personalizadas simulando un satélite NOAA en terminal sin dependencias de GUI.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    # Mode selection group
    group = parser.add_argument_group("Opciones Principales")
    group.add_argument("-i", "--interactive", action="store_true", help="Iniciar el asistente de consola interactivo paso a paso.")
    group.add_argument("-a", "--image-a", type=str, help="Ruta de archivo local o URL de internet para la Imagen A.")
    group.add_argument("-b", "--image-b", type=str, help="Ruta de archivo local o URL de internet para la Imagen B.")
    
    # Transmission parameters
    trans = parser.add_argument_group("Opciones de Transmisión SDR")
    trans.add_argument("-f", "--freq", type=float, default=137.5, help="Frecuencia de transmisión en MHz (por defecto: 137.5).")
    trans.add_argument("-s", "--samp-rate", type=float, default=2.4, help="Frecuencia de muestreo (Sample Rate) del SDR en MSps (por defecto: 2.4).")
    trans.add_argument("-m", "--mode", type=str, choices=list(SCRIPTS_MAP.keys()), default="simulate",
                       help="Modo de transmisión o SDR a utilizar. Opciones:\n"
                            "  simulate           - Simulación (sin SDR | audio y espectro en pantalla)\n"
                            "  simulate-no-audio  - Simulación (sin SDR | sin salida de audio)\n"
                            "  hackrf             - Transmisión real usando HackRF\n"
                            "  bladerf            - Transmisión real usando bladeRF\n"
                            "  limesdr            - Transmisión real usando LimeSDR\n"
                            "  pluto              - Transmisión real usando PlutoSDR\n"
                            "  usrp               - Transmisión real usando USRP")
    trans.add_argument("--no-transmit", action="store_true", help="Solo preparar imágenes, codificar a APT y modular a WAV, omitiendo la ejecución de GNU Radio.")
    trans.add_argument("--sdr-python", type=str, help="Ruta al intérprete Python de GNU Radio/SDR (por defecto usa la ruta del sistema).")
    
    # Output and History config
    other = parser.add_argument_group("Opciones de Historial y Salida")
    other.add_argument("-o", "--output-dir", type=str, help="Ruta de carpeta personalizada donde guardar archivos generados.")
    other.add_argument("--history", type=str, choices=["list", "clear", "export-csv", "export-md"],
                       help="Realiza operaciones sobre el historial de transmisiones:\n"
                            "  list       - Listar registros de historial en terminal\n"
                            "  clear      - Vaciar todos los registros del historial\n"
                            "  export-csv - Exportar historial a un archivo CSV en el directorio de salida\n"
                            "  export-md  - Exportar historial a un archivo Markdown en el directorio de salida")
    
    args = parser.parse_args()
    
    # If no arguments provided, or if interactive flag is set, run wizard
    if len(sys.argv) == 1 or args.interactive:
        run_interactive_wizard()
        return
        
    # If history operation requested
    if args.history:
        handle_history_command(args.history, args.output_dir)
        return
        
    # If standard parameters provided
    if args.image_a or args.image_b:
        if not args.image_a or not args.image_b:
            color_print(Colors.FAIL, "[-] Error: En el modo automatizado, se deben proveer AMBAS imágenes A y B (-a y -b).")
            sys.exit(1)
            
        success = run_pipeline(
            img_a_src=args.image_a,
            img_b_src=args.image_b,
            freq=args.freq,
            samp_rate=args.samp_rate,
            mode=args.mode,
            output_dir_path=args.output_dir,
            no_transmit=args.no_transmit,
            sdr_python=args.sdr_python
        )
        if not success:
            sys.exit(1)
    else:
        # User supplied some arguments but not enough for pipeline and not interactive
        parser.print_help()

if __name__ == "__main__":
    main()
