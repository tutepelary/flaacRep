import sys
import numpy
import matplotlib.pyplot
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

    if posicion + frames > total:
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

# Ventana
fig = matplotlib.pyplot.figure("Ecualizador", figsize=(10, 7.5))

axSenal = fig.add_axes([0.08, 0.05, 0.84, 0.38])
axSenal.set_ylim(-1, 1)
axSenal.set_title("Senal: original (negro) y procesada (rojo)")
lista = axSenal.plot(original, color="black")
lineaOriginal = lista[0]
lista = axSenal.plot(procesada, color="red")
lineaProcesada = lista[0]

# Actualizar pantalla
def actualizar(n):
    lineaOriginal.set_ydata(original)
    lineaProcesada.set_ydata(procesada)
    return [lineaOriginal, lineaProcesada]

# Arrancar
salidaAudio = sounddevice.OutputStream(samplerate=fs, channels=1, blocksize=bloque, callback=procesar, latency="high")
salidaAudio.start()
animacion = matplotlib.animation.FuncAnimation(fig, actualizar, interval=50, blit=True, cache_frame_data=False)
matplotlib.pyplot.show()
salidaAudio.stop()