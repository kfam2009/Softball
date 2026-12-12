# -*- coding: utf-8 -*-
# Panel Go - At Bat rapido para CloudGFX Baseball - Softball (v5 exe)
import asyncio, ctypes, json, os, re, time
import tkinter as tk
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
import pyautogui
from PIL import ImageGrab, ImageOps
import winocr

pyautogui.PAUSE = 0.03
pyautogui.FAILSAFE = True

# ===== POSICIONES (CloudGFX maximizado) =====
FILAS_Y = [200, 239, 277, 315, 354, 392, 430, 469, 507]
LEER_X1, LEER_X2 = 176, 340
ALTO_MEDIO = 16
CLIC_FILA_X = 280
BOTON_AT_BAT = (551, 918)      # boton "At Bat," de la grilla (fila D)
IGNORAR = {"0"}
TITULO_CLOUDGFX = "CloudGFX Baseball"
ESPERA_ENTRE_CLICS = 0.35      # si no toma, subir a 0.6
ESPERA_APAGAR = 0.6            # pausa entre apagar y volver a prender
DURACION_AL_AIRE = 2.0         # segundos que queda el grafico At Bat
# ============================================

import sys
BASE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
CONFIG = os.path.join(BASE, "at_bat_config.json")
_loop = asyncio.new_event_loop()
_idioma = None
_CORRIGE = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1",
                          "i": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2"})

def ocr(img):
    global _idioma
    for lang in ([_idioma] if _idioma else ["es", "es-AR", "es-ES", "en", "en-US"]):
        try:
            r = _loop.run_until_complete(winocr.recognize_pil(img, lang))
            _idioma = lang
            return r.text or ""
        except Exception:
            continue
    raise RuntimeError("Windows no tiene idioma de OCR instalado")

def leer_lineup():
    filas = {}
    for i, y in enumerate(FILAS_Y):
        img = ImageGrab.grab(bbox=(LEER_X1, y - ALTO_MEDIO, LEER_X2, y + ALTO_MEDIO))
        img = ImageOps.autocontrast(ImageOps.invert(img.convert("L")))
        img = img.resize((img.width * 3, img.height * 3))
        img = ImageOps.expand(img, border=20, fill=255).convert("RGB")
        texto = ocr(img).strip()
        if not texto:
            continue
        primero = texto.split()[0].translate(_CORRIGE)
        m = re.match(r"(\d{1,3})", primero)
        if m and m.group(1) not in filas:
            filas[m.group(1)] = (y, i + 1)
    return filas

def boton_prendido():
    """True si el boton At Bat esta en ON (rojo)."""
    x, y = BOTON_AT_BAT
    mx, my = pyautogui.position()
    if abs(mx - x) < 60 and abs(my - y) < 30:
        pyautogui.moveTo(x, y - 80)
        time.sleep(0.15)
    img = ImageGrab.grab(bbox=(x - 25, y - 6, x + 25, y + 6)).convert("RGB")
    rojos = 0
    for r, g, b in img.getdata():
        if r > 140 and g < 90 and b < 90:
            rojos += 1
    return rojos > 50

def ventana_cloudgfx():
    try:
        v = pyautogui.getWindowsWithTitle(TITULO_CLOUDGFX)
        return v[0] if v else None
    except Exception:
        return None

def cloudgfx_ok():
    v = ventana_cloudgfx()
    if not v:
        return "No encuentro CloudGFX abierto"
    try:
        if not v.isMaximized:
            return "Maximiza CloudGFX"
    except Exception:
        pass
    return None

def traer_al_frente():
    v = ventana_cloudgfx()
    if v:
        try:
            v.activate()
        except Exception:
            pass
        time.sleep(0.25)

def clic_lento(x, y, ctrl=False):
    pyautogui.moveTo(x, y, duration=0.08)
    time.sleep(0.08)
    if ctrl:
        pyautogui.keyDown("ctrl")
        time.sleep(0.06)
    try:
        pyautogui.mouseDown()
        time.sleep(0.07)
        pyautogui.mouseUp()
        time.sleep(0.06)
    finally:
        if ctrl:
            pyautogui.keyUp("ctrl")

class App:
    def __init__(self, root):
        self.root = root
        root.title("At Bat")
        root.attributes("-topmost", True)
        root.resizable(False, False)
        root.configure(bg="#1e2a38")
        self.entry = tk.Entry(root, font=("Segoe UI", 26, "bold"), width=4, justify="center")
        self.entry.grid(row=0, column=0, padx=8, pady=6)
        self.entry.bind("<Return>", self.al_bate)
        self.entry.bind("<KP_Enter>", self.al_bate)
        tk.Button(root, text="Leer\nlineup", font=("Segoe UI", 8), command=self.probar
                  ).grid(row=0, column=1, padx=(0, 8))
        marco = tk.Frame(root, bg="#1e2a38")
        marco.grid(row=0, column=2, padx=(0, 8))
        tk.Label(marco, text="Seg.", font=("Segoe UI", 8), bg="#1e2a38", fg="#cfd8e3").pack()
        self.seg = tk.Spinbox(marco, from_=1, to=15, increment=0.5, width=4,
                              font=("Segoe UI", 11), justify="center")
        self.seg.delete(0, tk.END)
        self.seg.insert(0, "2")
        self.seg.pack()
        self.estado = tk.Label(root, text="Numero + Enter", font=("Segoe UI", 9),
                               bg="#1e2a38", fg="#cfd8e3", width=28, anchor="w")
        self.estado.grid(row=1, column=0, columnspan=3, padx=8, pady=(0, 6))
        try:
            with open(CONFIG) as f:
                cfg = json.load(f)
            root.geometry("+%d+%d" % tuple(cfg["pos"]))
            self.seg.delete(0, tk.END)
            self.seg.insert(0, str(cfg.get("seg", 2)))
        except Exception:
            root.geometry("+1440+900")
        root.protocol("WM_DELETE_WINDOW", self.cerrar)
        root.after(200, self.volver_al_cuadro)

    def msg(self, texto, color="#cfd8e3"):
        self.estado.config(text=texto, fg=color)
        self.root.update_idletasks()

    def volver_al_cuadro(self):
        self.entry.delete(0, tk.END)
        x = self.entry.winfo_rootx() + self.entry.winfo_width() // 2
        y = self.entry.winfo_rooty() + self.entry.winfo_height() // 2
        pyautogui.click(x, y)
        self.entry.focus_force()

    def probar(self):
        aviso = cloudgfx_ok()
        if aviso:
            self.msg(aviso, "#ff8080"); return
        filas = leer_lineup()
        estado = "ON" if boton_prendido() else "OFF"
        self.msg("Lei: " + (" ".join(filas) if filas else "nada") + " | AtBat " + estado, "#ffd966")
        self.volver_al_cuadro()

    def al_bate(self, _evento=None):
        num = self.entry.get().strip()
        if not num.isdigit():
            self.entry.delete(0, tk.END); return
        if num in IGNORAR:
            self.msg("El %s no se usa" % num, "#ff8080")
            self.entry.delete(0, tk.END); return
        aviso = cloudgfx_ok()
        if aviso:
            self.msg(aviso, "#ff8080"); return
        filas = leer_lineup()
        if num not in filas:
            self.msg("No encontre el %s" % num, "#ff8080")
            self.entry.delete(0, tk.END); return
        y, fila = filas[num]
        traer_al_frente()
        if boton_prendido():
            clic_lento(*BOTON_AT_BAT)          # apaga el anterior
            time.sleep(ESPERA_APAGAR)
        clic_lento(CLIC_FILA_X, y, ctrl=True)  # elige jugador
        time.sleep(ESPERA_ENTRE_CLICS)
        clic_lento(*BOTON_AT_BAT)              # prende At Bat
        self.msg("Al aire: %s (fila %d)..." % (num, fila), "#ffd966")
        try:
            dur = float(self.seg.get().replace(",", "."))
        except Exception:
            dur = DURACION_AL_AIRE
        time.sleep(max(0.5, dur))
        clic_lento(*BOTON_AT_BAT)              # lo saca (siempre)
        time.sleep(0.1)
        self.msg("Al bate: %s (fila %d) OK" % (num, fila), "#7CFC9A")
        self.volver_al_cuadro()

    def cerrar(self):
        try:
            with open(CONFIG, "w") as f:
                json.dump({"pos": [self.root.winfo_x(), self.root.winfo_y()],
                           "seg": self.seg.get()}, f)
        except Exception:
            pass
        self.root.destroy()

def autoprueba():
    """Prueba el OCR sin abrir ventana (la usa GitHub al compilar)."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (420, 80), "white")
    d = ImageDraw.Draw(img)
    d.text((10, 10), "22 H. Huang, 1B", fill="black", font=ImageFont.truetype("arial.ttf", 44))
    with open(os.path.join(BASE, "autoprueba.txt"), "w") as f:
        f.write(ocr(img))


if __name__ == "__main__":
    if "--autoprueba" in sys.argv:
        autoprueba()
        raise SystemExit(0)
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()
