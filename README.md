# APT-Tx-cli

`APT-Tx-cli` es una herramienta en línea de comandos (CLI) 100% escrita en Python y con **cero dependencias de interfaz gráfica (no GUI)**. Permite convertir cualquier par de imágenes (A y B) en una señal analógica en formato **APT (Automatic Picture Transmission)** modulada en amplitud (AM) y guardarla como archivo de audio `.wav`, ideal para ser transmitida mediante radios definidas por software (SDR) simulando el pase de un satélite meteorológico NOAA POES.

Diseñada especialmente para su ejecución en servidores sin entorno de escritorio, contenedores, y para integrarse sin problemas en scripts de automatización en **Linux, macOS y Windows**.

---

## 🛠️ Instalación y Requisitos

Asegúrate de tener instalado [Python 3](https://www.python.org/downloads/) (preferiblemente `>=3.12`) y [GNU Radio Companion](https://wiki.gnuradio.org/index.php/InstallingGR).

1. Navega a la carpeta del proyecto:
   ```bash
   cd APT-Tx-cli
   ```

2. Crea y activa un entorno virtual (`venv`) antes de proceder con la instalación para evitar conflictos globales:
   ```bash
   python3 -m venv venv

   #Luego activa el entorno virtual con:
   source venv/bin/activate  # En Linux/macOS
   # o
   .\venv\Scripts\activate   # En Windows
   ```

3. Instala las dependencias necesarias:
   ```bash
   pip install -r requirements.txt
   ```

---

## 🚀 Modos de Uso

Esta CLI ofrece dos formas sumamente intuitivas y versátiles de trabajar:

### 1. Asistente Interactivo Paso a Paso 🧙‍♂️ (TUI)
Si ejecutas el script sin argumentos, o utilizando el flag `-i`/`--interactive`, se iniciará un intuitivo asistente por consola (Interfaz de Usuario de Terminal, TUI). Éste te guiará detalladamente en cada paso del proceso (descarga de imágenes, preprocesamiento, codificación APT, modulación AM a WAV y opciones de transmisión SDR) exactamente igual que la [versión con GUI](https://tcasaniv.github.io/APT-Tx-web) pero de forma 100% textual.

```bash
python3 src/main.py --interactive
```

---

### 2. Modo Pipeline Automatizado ⚙️
Ideal para automatizar tareas, cron jobs o integrarlo dentro de scripts bash. Permite realizar todo el proceso de conversión de una sola vez mediante argumentos en la consola.

#### Sintaxis Básica:
```bash
python3 src/main.py -a <IMAGEN_A> -b <IMAGEN_B> [OPCIONES]
```

* **`-a` / `--image-a`**: Ruta local o URL web (comenzando con `http://` o `https://`) para la Imagen A.
* **`-b` / `--image-b`**: Ruta local o URL web para la Imagen B.

#### Opciones Disponibles:
* **`-f` / `--freq`**: Frecuencia de transmisión en MHz (Ej: `137.5`). *Por defecto: 137.5*.
* **`-s` / `--samp-rate`**: Frecuencia de muestreo (Sample Rate) del SDR en MSps (Ej: `2.4`). *Por defecto: 2.4*.
* **`-m` / `--mode`**: Dispositivo SDR o tipo de simulación. Opciones:
  * `simulate` (Simulación sin SDR | audio y espectro en pantalla) - *Por defecto*
  * `simulate-no-audio` (Simulación sin SDR | sin salida de audio)
  * `hackrf` (Transmisión real usando HackRF)
  * `bladerf` (Transmisión real usando bladeRF)
  * `limesdr` (Transmisión real usando LimeSDR)
  * `pluto` (Transmisión real usando PlutoSDR)
  * `usrp` (Transmisión real usando USRP)
* **`--no-transmit`**: Realiza el preprocesamiento, la codificación APT y la modulación a WAV, pero **omite** el lanzamiento del script de GNU Radio. Útil si solo deseas generar el archivo `.wav`.
* **`--sdr-python`**: Ruta personalizada al intérprete Python de GNU Radio/SDR (por ejemplo, para correr fuera de un virtual environment `venv` activo que no cuente con PyQt5 o GNU Radio). *Por defecto: usa el Python del sistema en Linux, brew en macOS y radioconda en Windows*.
* **`-o` / `--output-dir`**: Directorio personalizado para guardar los archivos generados. *Por defecto: `~/APT-Tx_Files`*.

#### Ejemplos de ejecución en Pipeline:

**Ejemplo 1**: Generar audio de prueba `.wav` a partir de dos URLs sin transmitir:
```bash
python3 src/main.py -a "https://url.com/imgA.jpg" -b "https://url.com/imgB.jpg" --no-transmit
```

**Ejemplo 2**: Ejecutar todo el proceso utilizando archivos locales y transmitir en frecuencia 137.9 MHz con un HackRF:
```bash
python3 src/main.py -a /ruta/imgA.png -b /ruta/imgB.png -m hackrf -f 137.9 -s 2.0
```

---

## 📜 Historial de Actividad

Cada procesamiento o transmisión queda registrado de manera automática en el archivo `history.json` ubicado en tu carpeta de archivos de salida. Puedes interactuar con este historial utilizando el flag `--history`:

* **Listar registros**:
  ```bash
  python3 src/main.py --history list
  ```
* **Exportar historial a Markdown** (crea un archivo `.md` en la carpeta de salida):
  ```bash
  python3 src/main.py --history export-md
  ```
* **Exportar historial a CSV**:
  ```bash
  python3 src/main.py --history export-csv
  ```
* **Vaciar historial**:
  ```bash
  python3 src/main.py --history clear
  ```

---

## 🤖 Integración en Scripts de Automatización (Bash)

Puedes incluir fácilmente `APT-Tx-cli` en tus scripts de Linux/macOS. Aquí tienes un ejemplo de script Bash (`auto_transmit.sh`) que rota imágenes automáticamente y realiza transmisiones satelitales programadas:

```bash
#!/bin/bash

# Directorio del proyecto
PROJECT_DIR="/home/usuario/GitHub/APT-Tx-cli"
# Carpeta donde están las imágenes diarias a transmitir
CAM_DIR="/home/usuario/sat_images"

# Tomar las imágenes más recientes de la carpeta
IMAGE_A=$(ls -t $CAM_DIR/camA_*.jpg | head -n 1)
IMAGE_B=$(ls -t $CAM_DIR/camB_*.jpg | head -n 1)

if [ -f "$IMAGE_A" ] && [ -f "$IMAGE_B" ]; then
    echo "Iniciando transmisión de pase satelital programada..."
    # Ejecutamos la transmisión a través del HackRF a 137.5MHz sin GUI
    python3 "$PROJECT_DIR/src/main.py" -a "$IMAGE_A" -b "$IMAGE_B" -m hackrf -f 137.5 -s 2.4
else
    echo "Error: No se encontraron imágenes recientes para transmitir."
    exit 1
fi
```

---

## 👥 Créditos y Licencia
Desarrollado originalmente por **Terry Joel Casani Valencia**.