# Compresor de Imágenes y Videos

Aplicación de escritorio para Windows que **reduce el peso de todas las imágenes (y opcionalmente videos) de una carpeta**, incluidas todas sus subcarpetas, y guarda el resultado en una carpeta de salida con **exactamente la misma estructura**.

Los archivos originales **nunca se modifican**.

---

## ✨ Funciones

- 📁 **Carpeta de entrada y de salida**: recorre todas las subcarpetas y recrea el mismo árbol en la salida (incluidas las carpetas vacías).
- 🖼️ **Imágenes**: JPG, PNG, WEBP, BMP y TIFF.
  - **Calidad** ajustable del 5 % al 100 %.
  - **Tamaño (resolución)** opcional: reduce el ancho/alto del 10 % al 100 %.
  - **Formato de salida**: mantener el original, convertir todo a JPG o a WEBP (el que menos pesa).
  - Respeta la orientación de las fotos de celular (EXIF).
  - BMP y TIFF se guardan como JPG porque pesan muchísimo.
  - Los PNG no tienen "calidad": se reducen limitando el número de colores.
- 🎬 **Videos (opcional)**: MP4, MOV, AVI, MKV, M4V, WMV, FLV, WEBM, 3GP, MTS, MPG…
  - Se recodifican a **MP4 (H.264 + AAC)**, compatible con cualquier reproductor.
  - Calidad: Alta, Media (recomendada) o Baja.
  - Resolución máxima: Original, 1080p, 720p o 480p.
  - Muestra el porcentaje de avance de cada video.
  - Si un video está dañado, se copia el original para no dejar huecos.
- 📄 **Documentos (opcional)**: copia sin cambios PDF, Word, Excel, PowerPoint, TXT, CSV, RTF y OpenOffice/LibreOffice, para que la carpeta de salida quede completa.
- 📦 **Otros archivos (opcional)**: copia cualquier otro archivo (zip, audio, etc.).
- ♻️ Si un archivo comprimido acaba pesando **más** que el original, se deja el original.
- 📊 Barra de progreso, registro de cada archivo (peso antes → después) y resumen del ahorro total.
- ⏹️ Se puede cancelar en cualquier momento, sin dejar archivos a medias.

---

## 📥 Instalación (usuarios)

1. Ve a la sección **[Releases](../../releases/latest)** de este repositorio.
2. Descarga **`CompresorImagenes.exe`**.
3. Ábrelo con doble clic. **No hace falta instalar nada**: Python y FFmpeg van incluidos dentro.

**Requisitos:** Windows 10 u 11 de 64 bits. (No funciona en Windows 7/8, 32 bits, Mac ni Linux; en esos casos usa la opción de ejecutar desde el código.)

### Avisos normales la primera vez

- **"Windows protegió su PC" (SmartScreen)**: aparece porque el programa no está firmado digitalmente. Pulsa **"Más información" → "Ejecutar de todas formas"**.
- **Antivirus**: algunos antivirus desconfían de los programas empaquetados con PyInstaller. Si lo bloquea, agrégalo como excepción.
- **Tarda unos segundos en abrir**: el .exe se descomprime antes de arrancar. Si la primera vez no abre, espera un momento y vuelve a intentarlo.

---

## 🚀 Cómo se usa

1. **Carpeta de entrada**: elige la carpeta con tus imágenes/videos.
2. **Carpeta de salida**: elige dónde guardar el resultado. Si no eliges ninguna, se propone `<nombre>_comprimidas` junto a la original. Debe ser distinta de la de entrada y no estar dentro de ella.
3. Ajusta la **calidad** (recomendado: 60–75 %) y, si quieres, el **tamaño**.
4. (Opcional) Marca **Comprimir también los videos** y elige calidad y resolución.
5. (Opcional) Marca qué **otros archivos** copiar sin cambios.
6. Pulsa **▶ Comprimir**. Al terminar, usa **Abrir carpeta de salida**.

> Los videos tardan bastante más que las fotos (aprox. lo que dura el video, según el equipo).

---

## 🐍 Ejecutar desde el código (Windows, Mac o Linux)

Requiere **Python 3.10 o superior** (con Tkinter, que viene incluido en el instalador oficial de Windows y Mac).

```bash
git clone https://github.com/jdmasoft/compresor-imagenes.git
cd compresor-imagenes
python -m pip install -r requirements.txt
python compresor_imagenes.py
```

En Linux puede que necesites instalar Tkinter aparte, por ejemplo: `sudo apt install python3-tk`.

---

## 🔨 Volver a compilar el .exe

### Opción rápida

En Windows, con Python instalado, haz doble clic en **`compilar.bat`**.
El script instala las dependencias (Pillow, imageio-ffmpeg y PyInstaller) y genera:

```
dist\CompresorImagenes.exe
```

### Opción manual

```powershell
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name CompresorImagenes --collect-binaries imageio_ffmpeg --collect-data imageio_ffmpeg compresor_imagenes.py
```

Qué hace cada opción:

| Opción | Para qué sirve |
|---|---|
| `--onefile` | Genera un único `.exe` con todo dentro. |
| `--windowed` | No abre una ventana de consola negra junto a la app. |
| `--name CompresorImagenes` | Nombre del ejecutable. |
| `--collect-binaries imageio_ffmpeg` / `--collect-data imageio_ffmpeg` | Mete FFmpeg dentro del `.exe` para poder comprimir videos sin instalar nada. |
| `--clean` | Borra la caché de compilaciones anteriores. |

El `.exe` resultante pesa unos 65 MB (la mayor parte es FFmpeg).
Las carpetas `build/` y `dist/` y el archivo `.spec` se generan al compilar y no se suben al repositorio.

> Para publicar una nueva versión: compila, crea un **Release** en GitHub y adjunta `dist\CompresorImagenes.exe`.

---

## 🧱 Estructura del proyecto

```
compresor_imagenes.py    # Código de la aplicación (Tkinter + Pillow + FFmpeg)
requirements.txt         # Dependencias para ejecutarla
requirements-build.txt   # Dependencias para compilar el .exe
compilar.bat             # Script de compilación para Windows
```

## 🛠️ Tecnologías

- [Python](https://www.python.org/) + Tkinter (interfaz)
- [Pillow](https://python-pillow.org/) (imágenes)
- [FFmpeg](https://ffmpeg.org/) vía [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) (videos)
- [PyInstaller](https://pyinstaller.org/) (empaquetado en .exe)
