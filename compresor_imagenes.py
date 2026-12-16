"""
Compresor de Imágenes
Reduce la calidad/peso de todas las imágenes de una carpeta (incluidas sus
subcarpetas) y las guarda en una carpeta de salida con la misma estructura.
"""
import os
import re
import shutil
import subprocess
import threading
import queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageOps

EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
EXT_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".wmv", ".flv", ".webm",
             ".3gp", ".mts", ".m2ts", ".mpg", ".mpeg"}
EXT_DOCS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".csv", ".ppt", ".pptx",
            ".pps", ".ppsx", ".odt", ".ods", ".odp", ".txt", ".rtf"}

FORMATOS = {
    "Mantener el original": None,
    "JPG (más compatible)": "JPEG",
    "WEBP (pesa menos)": "WEBP",
}

# CRF de x264: número más alto = menos calidad y menos peso
CALIDAD_VIDEO = {
    "Alta (se nota poco)": 23,
    "Media (recomendada)": 28,
    "Baja (pesa muy poco)": 33,
}
RESOLUCION_VIDEO = {
    "Original": None,
    "1080p (Full HD)": 1080,
    "720p (HD)": 720,
    "480p": 480,
}

SIN_VENTANA = 0x08000000 if os.name == "nt" else 0  # oculta la consola de ffmpeg


def obtener_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def duracion_video(ffmpeg, origen: Path):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(origen)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", creationflags=SIN_VENTANA)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0


def comprimir_video(ffmpeg, origen: Path, destino: Path, crf: int, altura, cancelar, al_avanzar):
    """Recodifica el video a MP4 (H.264 + AAC). Devuelve la ruta final o None si se canceló."""
    destino = destino.with_suffix(".mp4")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.stem + ".comprimiendo.mp4")
    duracion = duracion_video(ffmpeg, origen)

    if altura:
        escala = f"scale=-2:'trunc(min({altura},ih)/2)*2'"
    else:
        escala = "scale='trunc(iw/2)*2':'trunc(ih/2)*2'"

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostats",
           "-i", str(origen), "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", escala, "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", "-progress", "pipe:1", str(temporal)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", creationflags=SIN_VENTANA)
    for linea in proc.stdout:
        if cancelar.is_set():
            proc.kill()
            proc.wait()
            temporal.unlink(missing_ok=True)
            return None
        if linea.startswith("out_time_us=") and duracion:
            try:
                seg = int(linea.split("=")[1]) / 1_000_000
                al_avanzar(min(100, seg * 100 / duracion))
            except ValueError:
                pass
    error = proc.stderr.read()
    if proc.wait() != 0:
        temporal.unlink(missing_ok=True)
        raise RuntimeError(error.strip().splitlines()[-1] if error.strip() else "ffmpeg falló")
    temporal.replace(destino)
    return destino


def tamano_legible(n):
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unidad}" if unidad != "B" else f"{n} B"
        n /= 1024
    return f"{n:.1f} TB"


def comprimir_imagen(origen: Path, destino: Path, calidad: int, escala: int, formato):
    """Comprime una imagen. Devuelve la ruta final escrita."""
    with Image.open(origen) as img:
        img = ImageOps.exif_transpose(img)  # respeta la rotación de la cámara

        if escala < 100:
            ancho = max(1, img.width * escala // 100)
            alto = max(1, img.height * escala // 100)
            img = img.resize((ancho, alto), Image.LANCZOS)

        ext = origen.suffix.lower()
        if formato is None:
            formato = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
                       ".bmp": "JPEG", ".tif": "JPEG", ".tiff": "JPEG"}[ext]
            if ext in (".bmp", ".tif", ".tiff"):
                destino = destino.with_suffix(".jpg")
        else:
            destino = destino.with_suffix(".jpg" if formato == "JPEG" else ".webp")

        destino.parent.mkdir(parents=True, exist_ok=True)

        if formato == "JPEG":
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                fondo = Image.new("RGB", img.size, (255, 255, 255))
                fondo.paste(img, mask=img.split()[-1])
                img = fondo
            elif img.mode != "RGB":
                img = img.convert("RGB")
            img.save(destino, "JPEG", quality=calidad, optimize=True, progressive=True)

        elif formato == "WEBP":
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() or img.mode == "P" else "RGB")
            img.save(destino, "WEBP", quality=calidad, method=6)

        else:  # PNG: no tiene "calidad", se reduce limitando la cantidad de colores
            if calidad < 95:
                colores = max(16, min(256, int(16 + (calidad / 95) * 240)))
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA")
                metodo = Image.Quantize.FASTOCTREE if img.mode == "RGBA" else Image.Quantize.MEDIANCUT
                img = img.quantize(colors=colores, method=metodo)
            img.save(destino, "PNG", optimize=True)

    return destino


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Compresor de Imágenes y Videos")
        self.geometry("720x720")
        self.minsize(640, 620)

        self.var_entrada = tk.StringVar()
        self.var_salida = tk.StringVar()
        self.var_calidad = tk.IntVar(value=70)
        self.var_escala = tk.IntVar(value=100)
        self.var_formato = tk.StringVar(value=list(FORMATOS)[0])
        self.var_copiar_docs = tk.BooleanVar(value=True)
        self.var_copiar_otros = tk.BooleanVar(value=False)
        self.var_mas_grande = tk.BooleanVar(value=True)
        self.var_videos = tk.BooleanVar(value=False)
        self.var_cal_video = tk.StringVar(value="Media (recomendada)")
        self.var_res_video = tk.StringVar(value="Original")

        self.cola = queue.Queue()
        self.cancelar = threading.Event()
        self.hilo = None

        self._construir_ui()
        self.after(100, self._leer_cola)

    # ---------------- Interfaz ----------------
    def _construir_ui(self):
        p = {"padx": 10, "pady": 5}
        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)
        marco.columnconfigure(1, weight=1)

        ttk.Label(marco, text="Carpeta de entrada:").grid(row=0, column=0, sticky="w", **p)
        ttk.Entry(marco, textvariable=self.var_entrada).grid(row=0, column=1, sticky="ew", **p)
        ttk.Button(marco, text="Buscar…", command=self._elegir_entrada).grid(row=0, column=2, **p)

        ttk.Label(marco, text="Carpeta de salida:").grid(row=1, column=0, sticky="w", **p)
        ttk.Entry(marco, textvariable=self.var_salida).grid(row=1, column=1, sticky="ew", **p)
        ttk.Button(marco, text="Buscar…", command=self._elegir_salida).grid(row=1, column=2, **p)

        # Calidad
        ttk.Label(marco, text="Calidad:").grid(row=2, column=0, sticky="w", **p)
        f_cal = ttk.Frame(marco)
        f_cal.grid(row=2, column=1, columnspan=2, sticky="ew", **p)
        f_cal.columnconfigure(0, weight=1)
        ttk.Scale(f_cal, from_=5, to=100, variable=self.var_calidad, orient="horizontal",
                  command=lambda v: self.var_calidad.set(int(float(v)))).grid(row=0, column=0, sticky="ew")
        self.lbl_calidad = ttk.Label(f_cal, width=24)
        self.lbl_calidad.grid(row=0, column=1, padx=(10, 0))
        self.var_calidad.trace_add("write", lambda *a: self._actualizar_etiquetas())

        # Tamaño
        ttk.Label(marco, text="Tamaño (resolución):").grid(row=3, column=0, sticky="w", **p)
        f_esc = ttk.Frame(marco)
        f_esc.grid(row=3, column=1, columnspan=2, sticky="ew", **p)
        f_esc.columnconfigure(0, weight=1)
        ttk.Scale(f_esc, from_=10, to=100, variable=self.var_escala, orient="horizontal",
                  command=lambda v: self.var_escala.set(int(float(v)))).grid(row=0, column=0, sticky="ew")
        self.lbl_escala = ttk.Label(f_esc, width=24)
        self.lbl_escala.grid(row=0, column=1, padx=(10, 0))
        self.var_escala.trace_add("write", lambda *a: self._actualizar_etiquetas())

        ttk.Label(marco, text="Formato de salida:").grid(row=4, column=0, sticky="w", **p)
        ttk.Combobox(marco, textvariable=self.var_formato, values=list(FORMATOS),
                     state="readonly").grid(row=4, column=1, sticky="w", **p)

        ttk.Checkbutton(marco, text="Si el archivo comprimido pesa más que el original, dejar el original",
                        variable=self.var_mas_grande).grid(row=5, column=1, columnspan=2, sticky="w", padx=10)

        # Videos (opcional)
        f_vid = ttk.LabelFrame(marco, text=" Videos ", padding=8)
        f_vid.grid(row=6, column=0, columnspan=3, sticky="ew", padx=10, pady=(10, 4))
        ttk.Checkbutton(f_vid, text="Comprimir también los videos (se guardan como MP4)",
                        variable=self.var_videos, command=self._estado_videos).grid(
            row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(f_vid, text="Calidad:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.cb_cal_video = ttk.Combobox(f_vid, textvariable=self.var_cal_video, width=22,
                                         values=list(CALIDAD_VIDEO), state="readonly")
        self.cb_cal_video.grid(row=1, column=1, sticky="w", padx=(5, 20), pady=(6, 0))
        ttk.Label(f_vid, text="Resolución máxima:").grid(row=1, column=2, sticky="w", pady=(6, 0))
        self.cb_res_video = ttk.Combobox(f_vid, textvariable=self.var_res_video, width=16,
                                         values=list(RESOLUCION_VIDEO), state="readonly")
        self.cb_res_video.grid(row=1, column=3, sticky="w", padx=5, pady=(6, 0))
        self._estado_videos()

        # Otros archivos (opcional)
        f_otr = ttk.LabelFrame(marco, text=" Otros archivos (se copian sin cambios) ", padding=8)
        f_otr.grid(row=7, column=0, columnspan=3, sticky="ew", padx=10, pady=4)
        ttk.Checkbutton(f_otr, text="Copiar documentos: PDF, Word, Excel, PowerPoint, TXT…",
                        variable=self.var_copiar_docs).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(f_otr, text="Copiar cualquier otro archivo (zip, audio, videos si no se comprimen…)",
                        variable=self.var_copiar_otros).grid(row=1, column=0, sticky="w")

        # Botones
        f_bot = ttk.Frame(marco)
        f_bot.grid(row=8, column=0, columnspan=3, pady=10)
        self.btn_iniciar = ttk.Button(f_bot, text="▶  Comprimir", command=self._iniciar)
        self.btn_iniciar.pack(side="left", padx=5)
        self.btn_cancelar = ttk.Button(f_bot, text="Cancelar", command=self.cancelar.set, state="disabled")
        self.btn_cancelar.pack(side="left", padx=5)
        self.btn_abrir = ttk.Button(f_bot, text="Abrir carpeta de salida", command=self._abrir_salida)
        self.btn_abrir.pack(side="left", padx=5)

        self.progreso = ttk.Progressbar(marco, mode="determinate")
        self.progreso.grid(row=9, column=0, columnspan=3, sticky="ew", **p)
        self.lbl_estado = ttk.Label(marco, text="Elige las carpetas y pulsa Comprimir.")
        self.lbl_estado.grid(row=10, column=0, columnspan=3, sticky="w", **p)

        f_log = ttk.Frame(marco)
        f_log.grid(row=11, column=0, columnspan=3, sticky="nsew", **p)
        marco.rowconfigure(11, weight=1)
        self.log = tk.Text(f_log, height=10, wrap="none", font=("Consolas", 9), state="disabled")
        sb = ttk.Scrollbar(f_log, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self._actualizar_etiquetas()

    def _actualizar_etiquetas(self):
        c = self.var_calidad.get()
        desc = "alta" if c >= 85 else "buena" if c >= 65 else "media" if c >= 40 else "baja"
        self.lbl_calidad.config(text=f"{c}%  (calidad {desc})")
        e = self.var_escala.get()
        self.lbl_escala.config(text="100% (sin cambiar)" if e >= 100 else f"{e}% del ancho/alto")

    def _estado_videos(self):
        estado = "readonly" if self.var_videos.get() else "disabled"
        self.cb_cal_video.config(state=estado)
        self.cb_res_video.config(state=estado)

    def _elegir_entrada(self):
        d = filedialog.askdirectory(title="Carpeta con las imágenes originales")
        if d:
            self.var_entrada.set(d)
            if not self.var_salida.get():
                self.var_salida.set(str(Path(d).parent / (Path(d).name + "_comprimidas")))

    def _elegir_salida(self):
        d = filedialog.askdirectory(title="Carpeta donde guardar las imágenes comprimidas")
        if d:
            self.var_salida.set(d)

    def _abrir_salida(self):
        s = self.var_salida.get()
        if s and Path(s).is_dir():
            os.startfile(s)

    def _escribir_log(self, texto):
        self.log.configure(state="normal")
        self.log.insert("end", texto + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------------- Proceso ----------------
    def _iniciar(self):
        entrada = Path(self.var_entrada.get().strip())
        salida = Path(self.var_salida.get().strip())
        if not entrada.is_dir():
            messagebox.showerror("Error", "La carpeta de entrada no existe.")
            return
        if not self.var_salida.get().strip():
            messagebox.showerror("Error", "Elige una carpeta de salida.")
            return
        ent_r, sal_r = entrada.resolve(), salida.resolve()
        if ent_r == sal_r:
            messagebox.showerror("Error", "La carpeta de salida debe ser distinta a la de entrada.")
            return
        if ent_r in sal_r.parents:
            messagebox.showerror("Error", "La carpeta de salida no puede estar dentro de la de entrada.")
            return

        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.cancelar.clear()
        self.btn_iniciar.config(state="disabled")
        self.btn_cancelar.config(state="normal")

        opciones = dict(
            calidad=self.var_calidad.get(),
            escala=self.var_escala.get(),
            formato=FORMATOS[self.var_formato.get()],
            copiar_docs=self.var_copiar_docs.get(),
            copiar_otros=self.var_copiar_otros.get(),
            mas_grande=self.var_mas_grande.get(),
            videos=self.var_videos.get(),
            crf=CALIDAD_VIDEO[self.var_cal_video.get()],
            altura=RESOLUCION_VIDEO[self.var_res_video.get()],
        )
        if opciones["videos"] and not obtener_ffmpeg():
            messagebox.showerror("Error", "No se encontró FFmpeg, necesario para comprimir videos.")
            self.btn_iniciar.config(state="normal")
            self.btn_cancelar.config(state="disabled")
            return
        self.hilo = threading.Thread(target=self._trabajar, args=(ent_r, sal_r, opciones), daemon=True)
        self.hilo.start()

    def _trabajar(self, entrada: Path, salida: Path, o):
        archivos = [f for f in entrada.rglob("*") if f.is_file()]
        imagenes, videos, copias = [], [], []
        for f in archivos:
            ext = f.suffix.lower()
            if ext in EXTENSIONES:
                imagenes.append(f)
            elif ext in EXT_VIDEO and o["videos"]:
                videos.append(f)
            elif ext in EXT_DOCS:
                if o["copiar_docs"]:
                    copias.append(f)
            elif o["copiar_otros"]:
                copias.append(f)
        total = len(imagenes) + len(videos) + len(copias)
        self.cola.put(("total", total))

        # Recrea todas las subcarpetas (incluso las vacías)
        for d in entrada.rglob("*"):
            if d.is_dir():
                (salida / d.relative_to(entrada)).mkdir(parents=True, exist_ok=True)
        salida.mkdir(parents=True, exist_ok=True)

        antes = despues = ok = errores = 0
        hechos = 0
        for f in imagenes:
            if self.cancelar.is_set():
                break
            rel = f.relative_to(entrada)
            try:
                peso_orig = f.stat().st_size
                final = comprimir_imagen(f, salida / rel, o["calidad"], o["escala"], o["formato"])
                peso_nuevo = final.stat().st_size
                if o["mas_grande"] and peso_nuevo >= peso_orig and o["escala"] >= 100:
                    final.unlink()
                    final = salida / rel
                    shutil.copy2(f, final)
                    peso_nuevo = peso_orig
                    nota = "(ya estaba optimizada, se copia igual)"
                else:
                    ahorro = 100 - peso_nuevo * 100 / peso_orig if peso_orig else 0
                    nota = f"{tamano_legible(peso_orig)} → {tamano_legible(peso_nuevo)}  (-{ahorro:.0f}%)"
                antes += peso_orig
                despues += peso_nuevo
                ok += 1
                self.cola.put(("log", f"✔ {rel}   {nota}"))
            except Exception as e:
                errores += 1
                self.cola.put(("log", f"✖ {rel}   ERROR: {e}"))
            hechos += 1
            self.cola.put(("progreso", hechos, str(rel)))

        ffmpeg = obtener_ffmpeg() if videos else None
        vid_ok = 0
        for f in videos:
            if self.cancelar.is_set():
                break
            rel = f.relative_to(entrada)
            n = hechos + 1
            try:
                peso_orig = f.stat().st_size
                final = comprimir_video(
                    ffmpeg, f, salida / rel, o["crf"], o["altura"], self.cancelar,
                    lambda pct, r=rel, n=n: self.cola.put(("video", n, str(r), pct)))
                if final is None:  # cancelado
                    break
                peso_nuevo = final.stat().st_size
                if o["mas_grande"] and peso_nuevo >= peso_orig and not o["altura"]:
                    final.unlink()
                    shutil.copy2(f, salida / rel)
                    peso_nuevo = peso_orig
                    nota = "(ya estaba optimizado, se copia igual)"
                else:
                    ahorro = 100 - peso_nuevo * 100 / peso_orig if peso_orig else 0
                    nota = f"{tamano_legible(peso_orig)} → {tamano_legible(peso_nuevo)}  (-{ahorro:.0f}%)"
                antes += peso_orig
                despues += peso_nuevo
                vid_ok += 1
                self.cola.put(("log", f"🎬 {rel}   {nota}"))
            except Exception as e:
                errores += 1
                try:  # para no dejar huecos en la carpeta, se copia el original
                    shutil.copy2(f, salida / rel)
                    extra = " (se copió el original sin comprimir)"
                except Exception:
                    extra = ""
                self.cola.put(("log", f"✖ {rel}   ERROR: {e}{extra}"))
            hechos += 1
            self.cola.put(("progreso", hechos, str(rel)))

        copiados = 0
        for f in copias:
            if self.cancelar.is_set():
                break
            rel = f.relative_to(entrada)
            try:
                (salida / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, salida / rel)
                copiados += 1
            except Exception as e:
                errores += 1
                self.cola.put(("log", f"✖ {rel}   ERROR al copiar: {e}"))
            hechos += 1
            self.cola.put(("progreso", hechos, str(rel)))
        if copiados:
            self.cola.put(("log", f"📄 {copiados} archivos copiados sin cambios (documentos y otros)."))

        self.cola.put(("fin", ok, vid_ok, copiados, errores, antes, despues, self.cancelar.is_set()))

    def _leer_cola(self):
        try:
            while True:
                msg = self.cola.get_nowait()
                tipo = msg[0]
                if tipo == "total":
                    self.progreso.config(maximum=max(1, msg[1]), value=0)
                    self.lbl_estado.config(text=f"Encontrados {msg[1]} archivos para procesar…")
                    if msg[1] == 0:
                        self._escribir_log("No se encontraron imágenes en la carpeta de entrada.")
                elif tipo == "log":
                    self._escribir_log(msg[1])
                elif tipo == "progreso":
                    self.progreso.config(value=msg[1])
                    self.lbl_estado.config(text=f"{msg[1]}/{int(self.progreso['maximum'])}  —  {msg[2]}")
                elif tipo == "video":
                    _, n, rel, pct = msg
                    self.lbl_estado.config(
                        text=f"{n}/{int(self.progreso['maximum'])}  —  🎬 {rel}  ({pct:.0f}%)")
                elif tipo == "fin":
                    _, ok, vid_ok, copiados, errores, antes, despues, cancelado = msg
                    ahorro = 100 - despues * 100 / antes if antes else 0
                    partes = [f"{ok} imágenes"]
                    if vid_ok:
                        partes.append(f"{vid_ok} videos")
                    resumen = (f"{'Cancelado. ' if cancelado else 'Terminado. '}"
                               f"Comprimidos: {', '.join(partes)}. Copiados: {copiados}. "
                               f"Errores: {errores}.\n"
                               f"{tamano_legible(antes)} → {tamano_legible(despues)} (ahorro {ahorro:.0f}%)")
                    self.lbl_estado.config(text=resumen)
                    self._escribir_log("\n" + resumen)
                    self.btn_iniciar.config(state="normal")
                    self.btn_cancelar.config(state="disabled")
                    if not cancelado:
                        messagebox.showinfo("Listo", resumen)
        except queue.Empty:
            pass
        self.after(100, self._leer_cola)


if __name__ == "__main__":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # texto nítido en pantallas HD
    except Exception:
        pass
    App().mainloop()
