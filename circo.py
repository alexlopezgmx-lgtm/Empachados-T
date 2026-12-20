"""
EL CIRCO  -  Ejercicio de programacion
======================================

Al correrlo no aparece nada... luego empiezan gritos de mujer y van saliendo
ventanas con caras por toda la pantalla:
  1) 30 ventanas chicas
  2) 10 ventanas mas grandes
  3) el gran final: la cara de la luna 10 veces, con gritos todavia peores

    python3 circo.py

Para salir: da clic en cualquier ventana y presiona ESC.

Todo usa solo la libreria estandar de Python:
  - tkinter -> las ventanas
  - math    -> los gritos se SINTETIZAN imitando como funciona la voz humana
               (cuerdas vocales + garganta + boca); no son audios descargados
  - wave    -> guardar el audio en un archivo .wav
"""

import hashlib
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
CARPETA_FOTOS = os.path.join(CARPETA, "fotos")    # fotos de las primeras 40 ventanas
FOTO_FINAL = os.path.join(CARPETA, "final.png")   # la cara del gran final

PAUSA_INICIAL_MS = 1500     # tiempo en el que "no pasa nada" antes de empezar

# Cada oleada parte la pantalla en (columnas, filas) y saca una ventana cada X ms
OLEADA_1 = (6, 5, 300)       # 6 x 5 = 30 ventanas chicas
OLEADA_2 = (5, 2, 450)       # 5 x 2 = 10 ventanas mas grandes
OLEADA_FINAL = (5, 2, 350)   # 5 x 2 = la cara final 10 veces

NOMBRE = "Rafa"
TITULOS = ["No te vayas", f"{NOMBRE} hola", f"{NOMBRE}, voltea", "Te estoy viendo",
           f"{NOMBRE}, ¿quieres jugar?", "Estoy detrás de ti", "No mires atrás",
           "Ya llegué", "Sigo aquí", "¿Por qué no me abres?", "No apagues la luz",
           "jijiji", f"{NOMBRE}, ven", "Ya es hora", f"Te extrañé, {NOMBRE}",
           "Abre la puerta", "Quédate conmigo", "Shhh...", f"{NOMBRE} {NOMBRE} {NOMBRE}",
           "¿Por qué tiemblas?", "Ya te vi", f"{NOMBRE}, no corras"]

SR = 22050       # muestras de audio por segundo


# ============================================================
#  LOS GRITOS  (cuando suena cada uno)
# ============================================================
# (segundo, semilla, duracion, tono, volumen, rasposo)
#   semilla = cada numero da un grito distinto
#   tono    > 1 = mas agudo
#   rasposo = 0 (voz limpia) ... 1 (voz rota, desgarrada)
GRITOS = [
    (1.0,  1, 2.4, 1.00, 1.00, 0.8),
    (4.8,  2, 1.6, 1.12, 0.40, 0.6),    # lejano
    (7.0,  3, 3.0, 0.95, 0.90, 0.9),
    (8.0,  4, 2.0, 1.20, 0.55, 0.8),    # dos gritando a la vez
    (12.6, 5, 1.5, 1.05, 0.35, 0.7),    # lejano
    (15.4, 6, 2.8, 1.05, 1.00, 1.0),
    (19.2, 7, 1.3, 1.00, 0.35, 0.6),
    (20.0, 8, 1.3, 1.25, 0.35, 0.7),
    (21.8, 9, 2.6, 0.92, 0.85, 0.9),
]
JADEOS = [0.45, 14.9, 21.3]             # inhalaciones desesperadas antes de gritar
DURACION_GRITOS = 25.0

# El gran final: varias gritando al mismo tiempo, mas fuerte y mas roto
GRITOS_FINAL = [
    (0.4, 21, 4.6, 1.00, 1.00, 1.0),
    (0.8, 22, 4.0, 1.18, 0.75, 1.0),
    (1.6, 23, 3.0, 0.90, 0.55, 1.0),
    (5.7, 24, 3.8, 1.06, 1.00, 1.0),
    (6.1, 25, 3.4, 1.25, 0.75, 1.0),
    (6.9, 26, 2.6, 0.95, 0.55, 1.0),
]
JADEOS_FINAL = [0.0, 5.2]
DURACION_FINAL = 10.0


# ============================================================
#  SINTESIS DE VOZ  (asi funciona la voz de verdad)
# ============================================================
# Formantes de una 'A' gritada: (frecuencia en Hz, ancho en Hz).
# Son las frecuencias en las que resuenan la garganta y la boca abierta.
FORMANTES_A = [(1050, 150), (1650, 170), (2950, 230), (4000, 320)]


def resonador(frecuencia, ancho):
    """Coeficientes de un filtro que 'resuena' en una frecuencia,
    como resuena la boca. (Filtro de 2 polos, el mismo de los sintetizadores
    de voz de los anos 80.)"""
    r = math.exp(-math.pi * ancho / SR)
    b = 2 * r * math.cos(2 * math.pi * frecuencia / SR)
    c = -r * r
    return (1 - b - c, b, c)


def grito(semilla, segundos, tono=1.0, rasposo=0.8):
    """Sintetiza un grito de mujer copiando como lo hace el cuerpo:

    1) CUERDAS VOCALES: se abren y cierran ~1200 veces por segundo y sueltan
       pulsos de aire (pulso de Rosenberg). Al gritar vibran mal: cada pulso
       sale un poco distinto (jitter y shimmer), uno fuerte y uno debil
       (la voz se 'rompe') y a veces la voz se quiebra de golpe.
    2) AIRE: ruido de aire que se cuela por la garganta.
    3) GARGANTA Y BOCA: filtros que resuenan en las formantes de la 'A'
       y convierten los pulsos en 'AAAAAH'.
    4) Al final se satura, como una garganta que ya no aguanta.
    """
    azar = random.Random(semilla)
    n = int(segundos * SR)
    pico = azar.uniform(1050, 1350) * tono       # el tono mas agudo del grito
    arranque = pico * azar.uniform(0.45, 0.6)
    quiebre = azar.uniform(0.65, 0.85)           # momento en que la voz se quiebra

    formantes = [(f * azar.uniform(0.94, 1.06), ancho) for f, ancho in FORMANTES_A]
    filtros = [resonador(f, ancho) for f, ancho in formantes]
    y1 = [0.0] * len(filtros)                    # memoria de cada filtro
    y2 = [0.0] * len(filtros)

    fase = 0.0              # en que parte del pulso vamos (0 a 1)
    flujo_antes = 0.0
    f_ciclo = arranque
    amp_ciclo = 1.0
    alterno = 1
    salida_antes = 0.0
    sonido = []
    for i in range(n):
        t = i / n
        # forma del tono: sube de golpe, se sostiene, se quiebra y se cae
        if t < 0.06:
            base = arranque + (pico - arranque) * math.sqrt(t / 0.06)
        elif t < quiebre:
            base = pico * (1 + 0.08 * (t - 0.06))
        else:
            base = pico * 0.6 * (1 - 0.35 * (t - quiebre) / (1 - quiebre))

        fase += f_ciclo / SR
        if fase >= 1.0:                          # empieza un nuevo pulso
            fase -= 1.0
            alterno = -alterno
            f_ciclo = base * (1 + 0.03 * math.sin(2 * math.pi * 6.5 * i / SR)
                                + azar.gauss(0, 0.015))            # jitter
            amp_ciclo = max(0.2, 1 + azar.gauss(0, 0.12))          # shimmer
            if azar.random() < rasposo:
                amp_ciclo *= 1 + 0.5 * rasposo * alterno           # voz rota
            if azar.random() < 0.03 * rasposo:
                f_ciclo *= azar.uniform(0.6, 1.4)                  # se quiebra
            # al gritar la boca se abre tanto que la 1a formante sigue al tono
            filtros[0] = resonador(max(formantes[0][0], 1.05 * f_ciclo), formantes[0][1])

        # pulso de Rosenberg: cuanto aire pasa en este momento del pulso
        if fase < 0.4:
            flujo = 0.5 * (1 - math.cos(math.pi * fase / 0.4))
        elif fase < 0.55:
            flujo = math.cos(math.pi * (fase - 0.4) / 0.3)
        else:
            flujo = 0.0
        flujo *= amp_ciclo

        aire = azar.uniform(-1, 1) * (0.1 + 0.3 * flujo) * rasposo
        x = (flujo - flujo_antes) * 4 + aire
        flujo_antes = flujo

        for k, (a, b, c) in enumerate(filtros):  # garganta y boca
            y = a * x + b * y1[k] + c * y2[k]
            y2[k] = y1[k]
            y1[k] = y
            x = y

        brillo = x - 0.85 * salida_antes         # realza los agudos (mas estridente)
        salida_antes = x
        volumen = min(1.0, t / 0.03, (1 - t) / 0.15) * (1 + 0.15 * math.sin(2 * math.pi * 5.3 * i / SR))
        sonido.append(volumen * brillo)

    pico_audio = max(abs(m) for m in sonido) or 1.0
    return [math.tanh(3 * m / pico_audio) for m in sonido]   # saturacion


def jadeo(semilla, segundos):
    """Una inhalacion desesperada: aire que entra rapido por la garganta."""
    azar = random.Random(semilla)
    filtros = [resonador(1300, 400), resonador(2800, 600)]
    y1, y2 = [0.0, 0.0], [0.0, 0.0]
    n = int(segundos * SR)
    sonido = []
    for i in range(n):
        x = azar.uniform(-1, 1)
        for k, (a, b, c) in enumerate(filtros):
            y = a * x + b * y1[k] + c * y2[k]
            y2[k] = y1[k]
            y1[k] = y
            x = y
        t = i / n
        sonido.append(x * math.sqrt(t) * (1 - t))     # entra rapido y se corta
    pico = max(abs(m) for m in sonido) or 1.0
    return [m / pico for m in sonido]


def zumbido(segundos):
    """Un zumbido grave de fondo: dos notas que 'chocan' entre si (un tritono)."""
    sonido = []
    for i in range(int(segundos * SR)):
        t = i / SR
        ola = 0.5 + 0.5 * math.sin(2 * math.pi * 0.15 * t)     # sube y baja lento
        sonido.append(ola * (math.sin(2 * math.pi * 110 * t) + 0.7 * math.sin(2 * math.pi * 153 * t)))
    return sonido


def mezclar(pista, segundo, sonido, volumen):
    """Suma 'sonido' a la pista empezando en 'segundo'."""
    inicio = int(segundo * SR)
    fin = min(len(pista), inicio + len(sonido))
    pista[inicio:fin] = [a + volumen * b for a, b in zip(pista[inicio:fin], sonido)]


def reverberacion(pista, cuanto=0.35):
    """Simula el sonido rebotando en las paredes de un cuarto (reverb de Schroeder):
    varios ecos cortitos que se repiten y se van apagando."""
    rebotes = [0.0] * len(pista)
    for ms, g in ((29.7, 0.80), (37.1, 0.78), (41.1, 0.76), (43.7, 0.74)):
        d = int(ms * SR / 1000)
        eco = pista[:]
        for i in range(d, len(eco)):
            eco[i] += g * eco[i - d]
        rebotes = [r + e / 4 for r, e in zip(rebotes, eco)]
    for ms, g in ((5.0, 0.7), (1.7, 0.7)):      # difusores: mezclan los ecos
        d = int(ms * SR / 1000)
        entrada = rebotes[:]
        for i in range(d, len(rebotes)):
            rebotes[i] = -g * entrada[i] + entrada[i - d] + g * rebotes[i - d]
    return [p + cuanto * r for p, r in zip(pista, rebotes)]


def guardar_wav(ruta, pista):
    """Guarda la pista como .wav de 16 bits."""
    pico = max(abs(m) for m in pista) or 1.0
    muestras = array("h", (int(m / pico * 0.9 * 32767) for m in pista))
    if sys.byteorder == "big":
        muestras.byteswap()          # el formato WAV siempre va en little-endian
    temporal = ruta + ".tmp"
    with wave.open(temporal, "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(SR)
        archivo.writeframes(muestras.tobytes())
    os.replace(temporal, ruta)       # asi nunca queda un archivo a medias


def componer(ruta, gritos, jadeos, duracion):
    """Arma una pista de terror y la guarda como archivo .wav."""
    pista = [0.0] * int(duracion * SR)
    mezclar(pista, 0, zumbido(duracion), 0.10)
    for segundo, semilla, segundos, tono, volumen, rasposo in gritos:
        mezclar(pista, segundo, grito(semilla, segundos, tono, rasposo), volumen)
    for segundo in jadeos:
        mezclar(pista, segundo, jadeo(int(segundo * 10), 0.45), 0.5)
    guardar_wav(ruta, reverberacion(pista))


# ============================================================
#  REPRODUCTOR  (toca un .wav en bucle en Windows, Mac o Linux)
# ============================================================
class Reproductor:
    def __init__(self):
        self.turno = 0          # cambia cada vez que se detiene o se cambia el audio
        self.proceso = None

    def tocar(self, ruta):
        """Toca 'ruta' en bucle. Si ya sonaba otra cosa, la cambia."""
        self.detener()
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(ruta, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
        else:
            threading.Thread(target=self._bucle, args=(ruta, self.turno), daemon=True).start()

    def _comando(self, ruta):
        if sys.platform == "darwin":
            return ["afplay", ruta]
        for programa, opciones in (("paplay", []), ("aplay", ["-q"]),
                                   ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
            if shutil.which(programa):
                return [programa] + opciones + [ruta]
        return None

    def _bucle(self, ruta, turno):
        comando = self._comando(ruta)
        if comando is None:
            print("No encontré cómo reproducir audio en este sistema :(")
            return
        while turno == self.turno:
            proceso = subprocess.Popen(comando, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.proceso = proceso
            if turno != self.turno:          # lo cambiaron mientras arrancaba
                proceso.terminate()
            proceso.wait()

    def detener(self):
        self.turno += 1
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(None, 0)
        elif self.proceso and self.proceso.poll() is None:
            self.proceso.terminate()


# ============================================================
#  LAS VENTANAS
# ============================================================
class Bolsa:
    """Saca cosas al azar sin repetir hasta que se acaban; luego se vuelve a llenar."""
    def __init__(self, cosas):
        self.cosas = list(cosas)
        self.dentro = []

    def sacar(self):
        if not self.dentro:
            self.dentro = self.cosas[:]
            random.shuffle(self.dentro)
        return self.dentro.pop()


def cargar_imagen(ruta_png):
    """Carga un .png; si el Tk de tu Python es viejo y no lee PNG, usa la copia .gif."""
    try:
        return tk.PhotoImage(file=ruta_png)
    except tk.TclError:
        return tk.PhotoImage(file=ruta_png[:-4] + ".gif")


class Circo:
    def __init__(self, musica, ruta_gritos, ruta_final, final_listo):
        self.musica = musica
        self.ruta_gritos = ruta_gritos
        self.ruta_final = ruta_final
        self.final_listo = final_listo
        self.raiz = tk.Tk()
        self.raiz.withdraw()                 # la ventana principal no se ve: "no aparece nada"
        self.raiz.bind_all("<Escape>", self.salir)
        self.ancho = self.raiz.winfo_screenwidth()
        self.alto = self.raiz.winfo_screenheight()
        self.ventanas = []
        self.termino = False

        fotos = [cargar_imagen(os.path.join(CARPETA_FOTOS, archivo))
                 for archivo in sorted(os.listdir(CARPETA_FOTOS)) if archivo.lower().endswith(".png")]
        self.fotos_chicas = Bolsa(fotos)
        self.fotos_grandes = Bolsa(f.zoom(3).subsample(2) for f in fotos)   # 1.5 veces mas grandes
        self.foto_final = cargar_imagen(FOTO_FINAL)
        self.titulos = Bolsa(TITULOS)

    def cuadricula(self, columnas, filas):
        """Parte la pantalla en cuadros y regresa el centro de cada uno, en desorden."""
        ancho = self.ancho // columnas
        alto = (self.alto - 60) // filas
        centros = [(c * ancho + ancho // 2, f * alto + alto // 2)
                   for f in range(filas) for c in range(columnas)]
        random.shuffle(centros)
        return centros

    def nueva_ventana(self, foto, centro_x, centro_y):
        ventana = tk.Toplevel(self.raiz)
        ventana.title(self.titulos.sacar())
        ventana.configure(bg="black")
        ventana.resizable(False, False)
        tk.Label(ventana, image=foto, bg="black", bd=0).pack()

        # centrada en su cuadro, movida un poco al azar, sin salirse de la pantalla
        x = centro_x - foto.width() // 2 + random.randint(-30, 30)
        y = centro_y - foto.height() // 2 + random.randint(-20, 20)
        x = min(max(0, x), max(0, self.ancho - foto.width()))
        y = min(max(0, y), max(0, self.alto - foto.height() - 40))
        ventana.geometry(f"+{x}+{y}")

        ventana.attributes("-topmost", True)  # siempre encima de todo
        ventana.protocol("WM_DELETE_WINDOW", lambda: self.cerrar_ventana(ventana))
        ventana.lift()
        ventana.focus_force()
        self.ventanas.append(ventana)

    def cerrar_ventana(self, ventana):
        self.ventanas.remove(ventana)
        ventana.destroy()
        if not self.ventanas and self.termino:   # cerraste todas: se acaba
            self.salir()

    def oleada(self, configuracion, elegir_foto, despues):
        """Saca una ventana en cada cuadro, una tras otra. Al acabar llama a 'despues'."""
        columnas, filas, intervalo = configuracion
        lugares = self.cuadricula(columnas, filas)

        def siguiente():
            if lugares:
                self.nueva_ventana(elegir_foto(), *lugares.pop())
                self.raiz.after(intervalo, siguiente)
            else:
                despues()
        siguiente()

    # --- el orden del susto ---
    def empezar(self):
        self.musica.tocar(self.ruta_gritos)
        self.oleada(OLEADA_1, self.fotos_chicas.sacar, self.segunda_oleada)

    def segunda_oleada(self):
        self.oleada(OLEADA_2, self.fotos_grandes.sacar, self.gran_final)

    def gran_final(self):
        if not self.final_listo.is_set():        # los gritos finales se siguen preparando
            self.raiz.after(200, self.gran_final)
            return
        self.musica.tocar(self.ruta_final)
        self.oleada(OLEADA_FINAL, lambda: self.foto_final, self.terminar)

    def terminar(self):
        self.termino = True

    def salir(self, evento=None):
        self.musica.detener()
        self.raiz.destroy()

    def correr(self):
        self.raiz.after(PAUSA_INICIAL_MS, self.empezar)
        self.raiz.mainloop()


def main():
    # Los audios se guardan en la carpeta temporal. Su nombre lleva una "huella"
    # de este archivo: si cambias el codigo, se vuelven a generar; si no, se reusan.
    huella = hashlib.sha1(open(__file__, "rb").read()).hexdigest()[:8]
    temporal = tempfile.gettempdir()
    ruta_gritos = os.path.join(temporal, f"circo_gritos_{huella}.wav")
    ruta_final = os.path.join(temporal, f"circo_final_{huella}.wav")

    if not os.path.exists(ruta_gritos):
        componer(ruta_gritos, GRITOS, JADEOS, DURACION_GRITOS)

    final_listo = threading.Event()

    def preparar_final():                        # se prepara mientras salen las ventanas
        if not os.path.exists(ruta_final):
            componer(ruta_final, GRITOS_FINAL, JADEOS_FINAL, DURACION_FINAL)
        final_listo.set()
    threading.Thread(target=preparar_final, daemon=True).start()

    musica = Reproductor()
    print("Para salir: da clic en cualquier ventana y presiona ESC")
    try:
        Circo(musica, ruta_gritos, ruta_final, final_listo).correr()
    finally:
        musica.detener()


if __name__ == "__main__":
    main()
