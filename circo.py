"""
EL CIRCO  -  Ejercicio de programacion
======================================

Al correrlo no aparece nada... luego empiezan gritos de mujer desgarradores
y van saliendo 30 ventanas con caras repartidas por toda la pantalla.

    python3 circo.py

Para salir: da clic en cualquier ventana y presiona ESC.

Todo usa solo la libreria estandar de Python:
  - tkinter -> las ventanas
  - math    -> los gritos se SINTETIZAN con senos y ruido (no se descargan)
  - wave    -> guardar el audio en un archivo .wav
"""

import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import wave
from array import array

# ============================================================
#  CONFIGURACION  (cambia estos valores y experimenta)
# ============================================================
CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_FOTOS = os.path.join(CARPETA, "fotos")   # mete aqui las fotos .png que quieras

COLUMNAS, FILAS = 6, 5      # 6 x 5 = 30 ventanas repartidas por la pantalla
PAUSA_INICIAL_MS = 1500     # tiempo en el que "no pasa nada" antes de empezar
INTERVALO_MS = 300          # tiempo entre una ventana y la siguiente

NOMBRE = "Rafa"
TITULOS = ["No te vayas", f"{NOMBRE} hola", f"{NOMBRE}, voltea", "Te estoy viendo",
           f"{NOMBRE}, ¿quieres jugar?", "Estoy detrás de ti", "No mires atrás",
           "Ya llegué", "Sigo aquí", "¿Por qué no me abres?", "No apagues la luz",
           "jijiji", f"{NOMBRE}, ven", "Ya es hora", f"Te extrañé, {NOMBRE}",
           "Abre la puerta", "Quédate conmigo", "Shhh...", f"{NOMBRE} {NOMBRE} {NOMBRE}",
           "¿Por qué tiemblas?", "Ya te vi", f"{NOMBRE}, no corras"]

SR = 22050       # muestras de audio por segundo


# ============================================================
#  LOS GRITOS  (cuando suena cada uno, en segundos)
# ============================================================
# (segundo, semilla, duracion, tono, volumen, al_reves)
# semilla = cada numero da un grito distinto.  tono > 1 = mas agudo.
LINEA_DE_TIEMPO = [
    (1.0,  1, 2.2, 1.00, 1.00, False),
    (4.5,  2, 1.6, 1.15, 0.45, False),   # lejano
    (7.0,  3, 2.8, 0.95, 0.90, False),
    (8.2,  4, 1.8, 1.20, 0.60, False),   # dos gritando a la vez
    (12.5, 5, 1.4, 1.00, 0.40, True),    # al reves
    (15.4, 6, 2.5, 1.05, 1.00, False),
    (19.0, 7, 1.2, 1.00, 0.35, False),   # lejanos
    (19.8, 8, 1.2, 1.25, 0.35, False),
    (21.5, 9, 2.5, 0.90, 0.80, False),   # este se alenta y se pone grave al final
]
DURACION_TOTAL = 25.0


# ============================================================
#  SINTESIS DE SONIDO  (todo se genera con matematicas)
# ============================================================
def grito(semilla, segundos, tono=1.0):
    """Sintetiza un grito de mujer desgarrador.
    - El tono sube de golpe a muy agudo (~1100 Hz), tiembla y al final se cae.
    - La voz se arma con armonicos; los que caen cerca de las 'formantes' de la
      vocal A (resonancias de la garganta y la boca) suenan mas fuerte: 'AAAAH'.
    - Para que suene desgarrado: la voz se 'rompe' (subarmonicos), se le mete
      aire (ruido) y se satura, como cuando la garganta ya no aguanta."""
    azar = random.Random(semilla)
    n = int(segundos * SR)
    formantes = [(950, 160), (1450, 200), (2900, 300), (3900, 400)]
    pico = azar.uniform(950, 1250) * tono
    arranque = pico * 0.6
    caida = pico * azar.uniform(0.55, 0.75)
    temblor = azar.uniform(6, 9)              # vibrato de la voz (veces por segundo)
    aspereza = azar.uniform(70, 140)          # que tan rasposa suena

    sonido = []
    fase = 0.0
    titubeo = 0.0
    aire = 0.0
    fuerzas, total = [], 1.0
    for i in range(n):
        t = i / n
        # forma del tono: sube rapido, se sostiene y se cae al final
        if t < 0.08:
            base = arranque + (pico - arranque) * t / 0.08
        elif t < 0.75:
            base = pico
        else:
            base = pico + (caida - pico) * (t - 0.75) / 0.25
        titubeo = 0.999 * titubeo + 0.002 * azar.uniform(-1, 1)   # la voz no es estable
        f = base * (1 + 0.035 * math.sin(2 * math.pi * temblor * i / SR) + titubeo)
        fase += 2 * math.pi * f / SR

        if i % 256 == 0:                      # recalcula la vocal cada tantito
            fuerzas = []
            k = 1
            while k * f < 7000:
                fk = k * f
                fuerza = 0.05 + sum(1 / (1 + ((fk - fr) / ancho) ** 2) for fr, ancho in formantes)
                fuerzas.append(fuerza / k ** 0.3)
                k += 1
            total = sum(fuerzas)

        voz = sum(a * math.sin((k + 1) * fase) for k, a in enumerate(fuerzas)) / total
        rotura = 1 + 0.45 * math.sin(fase / 2) + 0.3 * math.sin(2 * math.pi * aspereza * i / SR)
        aire = 0.6 * aire + 0.4 * azar.uniform(-1, 1)
        volumen = min(1.0, t / 0.02, (1 - t) / 0.25)
        sonido.append(math.tanh(2.5 * volumen * (voz * rotura + 0.35 * aire)))   # saturado
    pico_audio = max(abs(m) for m in sonido) or 1.0
    return [m / pico_audio for m in sonido]


def respiracion(semilla, segundos):
    """Una inhalacion agitada antes de gritar: aire (ruido) que sube y baja."""
    azar = random.Random(semilla)
    n = int(segundos * SR)
    aire = 0.0
    sonido = []
    for i in range(n):
        aire = 0.8 * aire + 0.2 * azar.uniform(-1, 1)
        sonido.append(math.sin(math.pi * i / n) * aire)
    pico = max(abs(m) for m in sonido) or 1.0
    return [m / pico for m in sonido]


def zumbido(segundos):
    """Un zumbido grave de fondo: dos notas que 'chocan' entre si (un tritono)."""
    f1, f2 = 110.0, 153.0
    sonido = []
    for i in range(int(segundos * SR)):
        t = i / SR
        ola = 0.5 + 0.5 * math.sin(2 * math.pi * 0.15 * t)     # sube y baja lento
        sonido.append(ola * (math.sin(2 * math.pi * f1 * t) + 0.7 * math.sin(2 * math.pi * f2 * t)))
    return sonido


def mezclar(pista, segundo, sonido, volumen):
    """Suma 'sonido' a la pista empezando en 'segundo'."""
    inicio = int(segundo * SR)
    fin = min(len(pista), inicio + len(sonido))
    pista[inicio:fin] = [a + volumen * b for a, b in zip(pista[inicio:fin], sonido)]


def eco(pista, segundos, cuanto):
    """Repite el sonido mas bajito un poco despues: suena como un pasillo vacio."""
    retraso = int(segundos * SR)
    for i in range(retraso, len(pista)):
        pista[i] += cuanto * pista[i - retraso]


def chasquidos(pista):
    """Clics al azar, como una grabacion vieja."""
    azar = random.Random(3)
    i = 0
    while i < len(pista):
        pista[i] += azar.choice((-1, 1)) * azar.uniform(0.02, 0.12)
        i += int(azar.uniform(0.03, 0.4) * SR)


def disco_chueco(pista):
    """Vuelve a 'leer' el audio a una velocidad que cambia tantito, como una cinta
    vieja. Al final la velocidad cae y todo se pone lento y grave."""
    salida = []
    pos = 0.0
    ultimo = len(pista) - 1
    while pos < ultimo:
        segundo = pos / SR
        velocidad = (1 + 0.012 * math.sin(2 * math.pi * 0.37 * segundo)
                       + 0.004 * math.sin(2 * math.pi * 1.9 * segundo))
        faltan = (ultimo - pos) / SR
        if faltan < 4:
            velocidad *= 0.55 + 0.45 * faltan / 4
        i = int(pos)
        salida.append(pista[i] + (pista[i + 1] - pista[i]) * (pos - i))
        pos += velocidad
    return salida


def guardar_wav(ruta, pista):
    """Guarda la pista como .wav de 16 bits."""
    pico = max(abs(m) for m in pista) or 1.0
    muestras = array("h", (int(m / pico * 0.9 * 32767) for m in pista))
    if sys.byteorder == "big":
        muestras.byteswap()          # el formato WAV siempre va en little-endian
    with wave.open(ruta, "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(SR)
        archivo.writeframes(muestras.tobytes())


def componer_gritos(ruta):
    """Arma toda la pista de terror y la guarda como archivo .wav."""
    pista = [0.0] * int(DURACION_TOTAL * SR)
    mezclar(pista, 0, zumbido(DURACION_TOTAL), 0.12)

    for segundo, semilla, duracion, tono, volumen, al_reves in LINEA_DE_TIEMPO:
        sonido = grito(semilla, duracion, tono)
        if al_reves:
            sonido = sonido[::-1]
        mezclar(pista, segundo, sonido, volumen)

    for segundo in (0.4, 14.8):                  # respira antes de los gritos fuertes
        mezclar(pista, segundo, respiracion(int(segundo), 0.55), 0.35)

    eco(pista, 0.31, 0.35)
    eco(pista, 0.53, 0.2)
    chasquidos(pista)
    guardar_wav(ruta, disco_chueco(pista))


# ============================================================
#  REPRODUCTOR  (toca el .wav en bucle en Windows, Mac o Linux)
# ============================================================
class Reproductor:
    def __init__(self, ruta):
        self.ruta = ruta
        self.sonando = False
        self.proceso = None

    def iniciar(self):
        self.sonando = True
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(self.ruta, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
        else:
            threading.Thread(target=self._bucle, daemon=True).start()

    def _comando(self):
        if sys.platform == "darwin":
            return ["afplay", self.ruta]
        for programa, opciones in (("paplay", []), ("aplay", ["-q"]),
                                   ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
            if shutil.which(programa):
                return [programa] + opciones + [self.ruta]
        return None

    def _bucle(self):
        comando = self._comando()
        if comando is None:
            print("No encontré cómo reproducir audio en este sistema :(")
            return
        while self.sonando:
            self.proceso = subprocess.Popen(comando, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.proceso.wait()

    def detener(self):
        self.sonando = False
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(None, 0)
        elif self.proceso and self.proceso.poll() is None:
            self.proceso.terminate()


# ============================================================
#  LAS VENTANAS
# ============================================================
def cargar_fotos():
    """Carga todas las fotos .png de la carpeta 'fotos'.
    Si el Tk de tu Python es viejo y no lee PNG, usa la copia .gif."""
    fotos = []
    for archivo in sorted(os.listdir(CARPETA_FOTOS)):
        if archivo.lower().endswith(".png"):
            ruta = os.path.join(CARPETA_FOTOS, archivo)
            try:
                fotos.append(tk.PhotoImage(file=ruta))
            except tk.TclError:
                fotos.append(tk.PhotoImage(file=ruta[:-4] + ".gif"))
    return fotos


class Circo:
    def __init__(self, musica):
        self.musica = musica
        self.raiz = tk.Tk()
        self.raiz.withdraw()                 # la ventana principal no se ve: "no aparece nada"
        self.raiz.bind_all("<Escape>", self.salir)
        self.ancho = self.raiz.winfo_screenwidth()
        self.alto = self.raiz.winfo_screenheight()
        self.fotos = cargar_fotos()
        self.ventanas = []

        # La pantalla se parte en una cuadricula: un lugar para cada ventana
        self.celda_ancho = self.ancho // COLUMNAS
        self.celda_alto = (self.alto - 60) // FILAS
        self.lugares = [(c, f) for f in range(FILAS) for c in range(COLUMNAS)]
        random.shuffle(self.lugares)         # en desorden, para que salgan por todos lados

        self.titulos = []                    # se revuelven para no repetir seguido
        self.bolsa_fotos = []                # igual con las fotos: salen todas antes de repetir

    def siguiente_foto(self):
        if not self.bolsa_fotos:
            self.bolsa_fotos = self.fotos[:]
            random.shuffle(self.bolsa_fotos)
        return self.bolsa_fotos.pop()

    def siguiente_titulo(self):
        if not self.titulos:
            self.titulos = TITULOS[:]
            random.shuffle(self.titulos)
        return self.titulos.pop()

    def nueva_ventana(self, columna, fila):
        foto = self.siguiente_foto()
        ventana = tk.Toplevel(self.raiz)
        ventana.title(self.siguiente_titulo())
        ventana.configure(bg="black")
        ventana.resizable(False, False)
        tk.Label(ventana, image=foto, bg="black", bd=0).pack()

        # centrada en su lugar de la cuadricula, movida un poco al azar
        x = columna * self.celda_ancho + (self.celda_ancho - foto.width()) // 2 + random.randint(-30, 30)
        y = fila * self.celda_alto + (self.celda_alto - foto.height()) // 2 + random.randint(-20, 20)
        x = min(max(0, x), self.ancho - foto.width())
        y = min(max(0, y), self.alto - foto.height() - 40)
        ventana.geometry(f"+{x}+{y}")

        ventana.attributes("-topmost", True)  # siempre encima de todo
        ventana.protocol("WM_DELETE_WINDOW", lambda: self.cerrar_ventana(ventana))
        ventana.lift()
        ventana.focus_force()
        self.ventanas.append(ventana)

    def cerrar_ventana(self, ventana):
        self.ventanas.remove(ventana)
        ventana.destroy()
        if not self.ventanas and not self.lugares:   # cerraste todas: se acaba
            self.salir()

    def aparecer(self):
        """Saca una ventana en el siguiente lugar libre, hasta llenar la pantalla."""
        if self.lugares:
            columna, fila = self.lugares.pop()
            self.nueva_ventana(columna, fila)
            self.raiz.after(INTERVALO_MS, self.aparecer)

    def empezar(self):
        self.musica.iniciar()                # un solo audio para todas las ventanas
        self.aparecer()

    def salir(self, evento=None):
        self.musica.detener()
        self.raiz.destroy()

    def correr(self):
        self.raiz.after(PAUSA_INICIAL_MS, self.empezar)
        self.raiz.mainloop()


def main():
    ruta_gritos = os.path.join(tempfile.gettempdir(), "circo_gritos.wav")
    componer_gritos(ruta_gritos)          # tarda unos segundos: la "calma" antes del susto
    musica = Reproductor(ruta_gritos)
    print("Para salir: da clic en cualquier ventana y presiona ESC")
    try:
        Circo(musica).correr()
    finally:
        musica.detener()


if __name__ == "__main__":
    main()
