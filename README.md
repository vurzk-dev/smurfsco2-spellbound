# 🍄 Smurfs&Co 2: Spellbound — Reborn

[![Descargas](https://img.shields.io/github/downloads/vurzk-dev/smurfsco2-spellbound/total?label=downloads%40all)](../../releases/latest)
[![Discord](https://img.shields.io/discord/1544079267388723200?logo=discord&label=Discord&color=blue)](https://discord.gg/r2wSKChnkF)
[![Licencia: GPL v3](https://img.shields.io/badge/GPL%20v3-blue)](http://www.gnu.org/licenses/gpl-3.0)

## 🎯 Nuestra Misión

**Smurfs&Co Reborn** nace con el objetivo de devolver a los fans el clásico **The Smurfs&Co 2: Spellbound**, liderado por **vurzk-dev (Markut)**. El proyecto busca preservar la experiencia original del juego Flash mediante un backend local en Python (Flask + AMF3) y la colección de assets preservados, permitiendo ejecutarlo tanto en navegadores antiguos con Flash como en navegadores modernos mediante **Ruffle**.

---

## 📁 Estructura del Repositorio

| Ruta | Descripción |
| :--- | :--- |
| `app.py` | Servidor local en Python (`Flask` + `Py3AMF`) que emula el gateway AMF3 (`/common/gateway.php`, `/common/getAmf.php`), localización (`/common/L10n/...`), persistencia de partidas y entrega de assets. |
| `game_data.py` | Definiciones de esquema del jugador, metadata inicial, cargador de plantilla (`build_new_player_from_template`), migraciones (`ensure_player_schema`) y utilidades de fechas. |
| `villages/initial.json` | Plantilla declarativa de la aldea y perfil inicial que se instancia para cada jugador nuevo. |
| `l10n_data.py` | Diccionario de localización (`L10N_STRINGS`) y traducción del juego. |
| `font_patch.py` | Parche dinámico en memoria para el SWF de fuentes (`fonts_latin.swf`) en Ruffle. |
| `tests/` | Suite de pruebas unitarias (`unittest`) para el servidor, esquema de datos y rutas portables. |
| `login.html` | Pantalla de inicio de sesión local (`/`) para seleccionar o crear tu perfil. |
| `index.html` | Contenedor del juego (`/game`) con integración de **Ruffle**, `flashvars` y callbacks de `ExternalInterface`. |
| `requirements.txt` | Dependencias Python fijadas (`Flask==3.1.3`, `py3amf==0.9.1`). |
| `Dockerfile` / `docker-compose.yml` | Empaquetado ligero en contenedor (~150 MB) montando `Spellbound/` y `sspp/` en modo solo lectura (`:ro`). |
| `Spellbound/` | Builds y assets principales del cliente (`main/45008/Smurfs2.swf`, librerías Flex `.swz`, `static/`, `_extra_`, `_fb_`). |
| `sspp/` | Segundo root de assets y respaldo histórico (`1,075` archivos exclusivos). Ver detalle en [ASSETS.md](ASSETS.md). |
| `ASSETS.md` | Auditoría y comparación detallada entre `Spellbound/` y `sspp/`. |
| `promotion/` | Páginas y recursos promocionales históricos (`sco`, `ccofb`, `ccotc`). |
| `test/` | Scripts y archivos auxiliares de prueba heredados del frontend. |
| `Spellbound_Static7_CDN_Production.txt` | Metadatos de referencia del CDN original. |

---

## ⚙️ Instalación y Ejecución del Servidor

### Opción 1: Ejecutable (Windows — Releases)
1. Descarga la última versión desde el apartado [Releases](https://github.com/vurzk-dev/smurfsco2-spellbound/releases).
2. Extrae el archivo `.zip` en una carpeta accesible.
3. Ejecuta `Smurfs and Co.exe`.

### Opción 2: Con Docker / Docker Compose (Recomendado para multiplataforma)
Los assets (`Spellbound/` y `sspp/`) pesan ~3.2 GB, por lo que **no se copian dentro de la imagen**; se montan en solo lectura (`:ro`) y las partidas/logs persisten en el volumen `smurfs_data` (`/data`).

1. Asegúrate de tener Docker y Docker Compose instalados.
2. Desde la raíz del repositorio, construye e inicia el contenedor:
   ```bash
   docker compose up --build
   ```
3. Abre `http://127.0.0.1:8080/` en tu navegador.
   *(Puedes cambiar el puerto publicado ejecutando `PORT=8090 docker compose up --build`).*

### Opción 3: Desde el código fuente (Python 3.9+)
1. Clona el repositorio y entra en la carpeta del proyecto:
   ```bash
   git clone https://github.com/vurzk-dev/smurfsco2-spellbound.git
   cd smurfsco2-spellbound
   ```
2. Crea un entorno virtual con **Python 3.9** e instala las dependencias:
   ```bash
   python3.9 -m venv .venv
   # En Linux/macOS:
   source .venv/bin/activate
   # En Windows (PowerShell):
   # .venv\Scripts\Activate.ps1

   pip install -r requirements.txt
   ```
3. Inicia el servidor:
   - **En Windows (puerto 80 por defecto):**
     ```bash
     python app.py
     ```
   - **En Linux/macOS sin `sudo` (puerto configurable, p. ej. `8080`):**
     ```bash
     PORT=8080 python app.py
     ```
     *(Si deseas usar el puerto `80` en Linux, ejecuta `sudo .venv/bin/python app.py`).*

---

## 🔧 Variables de Entorno

| Variable | Por defecto | Descripción |
| :--- | :--- | :--- |
| `HOST` | `127.0.0.1` | Interfaz de escucha (`0.0.0.0` en Docker). |
| `PORT` | `80` | Puerto HTTP del servidor (`8080` en Docker). |
| `SMURFS_DATA_DIR` | `./data` (con fallback a `~/.local/share/smurfsco2-spellbound` o `/tmp` si el directorio no es escribible) | Carpeta base portable para partidas y logs. |
| `SMURFS_SAVES_DIR` | `<SMURFS_DATA_DIR>/saves` (o `./saves` si ya existe de versiones previas) | Carpeta donde se guardan los perfiles `<usuario>.json`. |
| `SMURFS_LOG_DIR` | `<SMURFS_DATA_DIR>/logs` | Carpeta donde se escribe `logs.txt`. |
| `SMURFS_LOG_TO_FILE` | `1` | Ponlo en `0` o `false` para registrar solo en consola (`stdout`/`stderr`). Si no hay permisos de escritura, el servidor hace fallback automático a consola. |

---

## 🌐 Cómo Jugar

### 🧭 En Navegadores Modernos (Google Chrome, Edge, Firefox, Brave — con Ruffle)
No necesitas instalar Adobe Flash Player. [index.html](index.html) carga automáticamente **Ruffle** (`@ruffle-rs/ruffle@nightly`) con los `flashvars` y puentes `ExternalInterface` configurados:

1. Asegúrate de tener `app.py` (o el contenedor Docker) corriendo.
2. Abre tu navegador moderno (por ejemplo **Google Chrome** o **Firefox**) y entra a:
   - `http://127.0.0.1/` (si corre en puerto `80`)
   - `http://127.0.0.1:8080/` (si corre con `PORT=8080` o Docker)
3. Ingresa tu nombre de usuario en la pantalla de login y haz clic en **Entrar al Juego**.
4. Si estás depurando, abre **DevTools (`F12`) → Console / Network** para revisar los logs de Ruffle y las peticiones AMF3.

### 🔦 En Navegadores Antiguos o Flash Standalone (Adobe Flash Player)
Para ejecutar el cliente con el motor original de Flash:

1. Usa un navegador compatible con Flash como [FlashBrowser v0.81](https://github.com/radubirsan/FlashBrowser/releases/tag/v0.81), o un navegador clásico con el plugin **Flash Player 32** (disponible en Internet Archive).
2. Con `app.py` ejecutándose, abre `http://127.0.0.1/` en FlashBrowser para pasar por el login y cargar el juego.
3. *(Opcional para depuración)* Si usas **Flash Player Content Debugger** standalone:
   ```bash
   flashplayer_32_sa_debug.exe "http://127.0.0.1/assets/Smurfs2.swf"
   ```

---

## 💾 Guardado de Partidas y Logs

- Los perfiles de cada jugador se guardan automáticamente en `<SMURFS_SAVES_DIR>/<usuario>.json` (por defecto `data/saves/<usuario>.json`, o `saves/<usuario>.json` si ya existía localmente).
- Los registros del servidor se almacenan en `<SMURFS_LOG_DIR>/logs.txt` (por defecto `data/logs/logs.txt`), y pueden desactivarse con `SMURFS_LOG_TO_FILE=0`.

---

## 🧪 Pruebas Unitarias y E2E

Ejecuta la suite de pruebas unitarias con:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Para ejecutar las pruebas automatizadas E2E con `google-chrome-dev` sobre `http://127.0.0.1:8080/`:

```bash
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 uv pip install --python .venv/bin/python -r requirements-dev.txt
E2E_CHROME=1 .venv/bin/python -m unittest tests/test_e2e_chrome.py -v
```

*(Opcional: usa `E2E_HEADLESS=0` para ver la ventana de Chrome o `E2E_USE_RUNNING_SERVER=1` si ya tienes el servidor corriendo en `http://127.0.0.1:8080/`).*

---

## 📜 Licencia

[![GPL v3](https://img.shields.io/badge/GPL%20v3-blue)](http://www.gnu.org/licenses/gpl-3.0)

```text
Smurfs&Co Reborn es un proyecto de preservación.
Copyright (C) 2026 vurzk-dev
See the GNU General Public License <https://www.gnu.org/licenses/>.
```
