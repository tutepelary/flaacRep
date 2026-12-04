import sys
import numpy
import matplotlib.pyplot
import matplotlib.widgets
import matplotlib.animation
import scipy.signal
import scipy.io.wavfile
import sounddevice

# Leer cancion
datos = scipy.io.wavfile.read(sys.argv[1])
fs = datos[0]
audio = datos[1]

if len(audio.shape) == 2:
    audio = audio[:, 0] / 2 + audio[:, 1] / 2

maximo = numpy.max(numpy.abs(audio))
audio = audio / maximo * 0.9
total = len(audio)

# Filtros
pasaBajas = scipy.signal.butter(2, 250, "lowpass", fs=fs, output="sos")
pasaAltas = scipy.signal.butter(2, 4000, "highpass", fs=fs, output="sos")
memBajas = numpy.zeros((1, 2))
memAltas = numpy.zeros((1, 2))

# Variables
bloque = 4096
posicion = 0
sonando = False

gBajos = 1.0
gMedios = 1.0
gAltos = 1.0
volumen = 0.8
compensa = 1.0

original = numpy.zeros(bloque)
procesada = numpy.zeros(bloque)

# Procesar audio
def procesar(salida, frames, tiempo, estado):
    global posicion, memBajas, memAltas, original, procesada

    if sonando == False or posicion + frames > total:
        salida.fill(0)
        return

    x = audio[posicion : posicion + frames]

    r = scipy.signal.sosfilt(pasaBajas, x, zi=memBajas)
    bajos = r[0]
    memBajas = r[1]

    r = scipy.signal.sosfilt(pasaAltas, x, zi=memAltas)
    altos = r[0]
    memAltas = r[1]

    medios = x - bajos - altos

    y = gBajos * bajos + gMedios * medios + gAltos * altos
    y = y * compensa * volumen
    y = numpy.clip(y, -1, 1)

    salida[:, 0] = y
    posicion = posicion + frames
    original = x
    procesada = y

# Curva
frecs = numpy.logspace(1.3, 4.3, 200)
r = scipy.signal.sosfreqz(pasaBajas, worN=frecs, fs=fs)
hBajas = r[1]
r = scipy.signal.sosfreqz(pasaAltas, worN=frecs, fs=fs)
hAltas = r[1]
hMedios = 1 - hBajas - hAltas

def curva():
    h = gBajos * hBajas + gMedios * hMedios + gAltos * hAltas
    return 20 * numpy.log10(numpy.abs(h))

# Ventana
fig = matplotlib.pyplot.figure("Ecualizador", figsize=(10, 7.5))

axTiempo = fig.add_axes([0.08, 0.945, 0.3, 0.04])
axTiempo.axis("off")
tiempo = axTiempo.text(0, 0.5, "", fontsize=12)

axBarra = fig.add_axes([0.08, 0.90, 0.84, 0.04])
axBarra.set_xlim(0, 1)
axBarra.set_ylim(-1, 1)
axBarra.axis("off")
axBarra.plot([0, 1], [0, 0], color="lightgray", linewidth=4)
lista = axBarra.plot([0, 0], [0, 0], color="red", linewidth=4)
avance = lista[0]
lista = axBarra.plot([0], [0], "o", color="red", markersize=12)
puntito = lista[0]

botonPlay = matplotlib.widgets.Button(fig.add_axes([0.45, 0.845, 0.1, 0.045]), "PLAY")

axCurva = fig.add_axes([0.08, 0.54, 0.52, 0.25])
axCurva.set_xscale("log")
axCurva.set_ylim(-15, 15)
axCurva.set_title("Curva del ecualizador")
axCurva.set_xlabel("Frecuencia (Hz)")
axCurva.set_ylabel("dB")
axCurva.grid(True)
lista = axCurva.plot(frecs, curva(), color="red")
lineaCurva = lista[0]

sliderBajos = matplotlib.widgets.Slider(fig.add_axes([0.68, 0.54, 0.03, 0.25]), "Bajos", -12, 12, valinit=0, orientation="vertical")
sliderMedios = matplotlib.widgets.Slider(fig.add_axes([0.76, 0.54, 0.03, 0.25]), "Medios", -12, 12, valinit=0, orientation="vertical")
sliderAltos = matplotlib.widgets.Slider(fig.add_axes([0.84, 0.54, 0.03, 0.25]), "Altos", -12, 12, valinit=0, orientation="vertical")
sliderVolumen = matplotlib.widgets.Slider(fig.add_axes([0.92, 0.54, 0.03, 0.25]), "Vol", 0, 100, valinit=80, valstep=1, orientation="vertical")

axSenal = fig.add_axes([0.08, 0.05, 0.84, 0.38])
axSenal.set_ylim(-1, 1)
axSenal.set_title("Senal: original (negro) y procesada (rojo)")
lista = axSenal.plot(original, color="black")
lineaOriginal = lista[0]
lista = axSenal.plot(procesada, color="red")
lineaProcesada = lista[0]

# Controles
def moverSliders(valor):
    global gBajos, gMedios, gAltos, volumen, compensa
    gBajos = 10 ** (sliderBajos.val / 20)
    gMedios = 10 ** (sliderMedios.val / 20)
    gAltos = 10 ** (sliderAltos.val / 20)
    volumen = sliderVolumen.val / 100

    mayor = gBajos
    if gMedios > mayor:
        mayor = gMedios
    if gAltos > mayor:
        mayor = gAltos
    if mayor < 1:
        mayor = 1
    compensa = 1 / mayor

    lineaCurva.set_ydata(curva())

def play(evento):
    global sonando, posicion
    if sonando == True:
        sonando = False
        botonPlay.label.set_text("PLAY")
    else:
        sonando = True
        botonPlay.label.set_text("PAUSA")
    if posicion + bloque > total:
        posicion = 0

def moverBarra(evento):
    global posicion
    if evento.inaxes == axBarra and evento.button == 1:
        posicion = int(evento.xdata * (total - bloque))

sliderBajos.on_changed(moverSliders)
sliderMedios.on_changed(moverSliders)
sliderAltos.on_changed(moverSliders)
sliderVolumen.on_changed(moverSliders)
botonPlay.on_clicked(play)
fig.canvas.mpl_connect("button_press_event", moverBarra)
fig.canvas.mpl_connect("motion_notify_event", moverBarra)

# Actualizar pantalla
def actualizar(n):
    lugar = posicion / total
    avance.set_xdata([0, lugar])
    puntito.set_xdata([lugar])

    segundos = int(posicion / fs)
    duracion = int(total / fs)
    tiempo.set_text("%02d:%02d / %02d:%02d" % (segundos / 60, segundos % 60, duracion / 60, duracion % 60))

    lineaOriginal.set_ydata(original)
    lineaProcesada.set_ydata(procesada)
    return [avance, puntito, tiempo, lineaOriginal, lineaProcesada]

# Arrancar
salidaAudio = sounddevice.OutputStream(samplerate=fs, channels=1, blocksize=bloque, callback=procesar, latency="high")
salidaAudio.start()
animacion = matplotlib.animation.FuncAnimation(fig, actualizar, interval=50, blit=True, cache_frame_data=False)
matplotlib.pyplot.show()
salidaAudio.stop()