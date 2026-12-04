import sys
import numpy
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

# Variables
bloque = 4096
posicion = 0

# Procesar audio
def procesar(salida, frames, tiempo, estado):
    global posicion

    if posicion + frames > total:
        salida.fill(0)
        return

    x = audio[posicion : posicion + frames]

    salida[:, 0] = x
    posicion = posicion + frames

# Arrancar
salidaAudio = sounddevice.OutputStream(samplerate=fs, channels=1, blocksize=bloque, callback=procesar, latency="high")
salidaAudio.start()
input("Presiona Enter para salir")
salidaAudio.stop()