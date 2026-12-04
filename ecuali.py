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

print("Frecuencia de muestreo:", fs)
print("Duracion:", total / fs, "segundos")