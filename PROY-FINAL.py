"""
Reproductor de un album con ecualizador de 3 bandas.
Pantalla ST7796S (SPI) + DAC PCM5102 (I2S) + 10 botones por GPIO.
Uso: python3 album_ecualizador.py "/home/tute/musica/MusicFlac/NombreDelAlbum"
"""
import io
import os
import sys
import time
import numpy
import scipy.signal
import soundfile
import sounddevice
from PIL import Image, ImageDraw, ImageFont
from mutagen import File
import RPi.GPIO as GPIO

from pantalla import init, imagen_a_region, fill, rgb, cleanup, WIDTH, HEIGHT

CARPETA_ALBUM = sys.argv[1]
DISPOSITIVO = "hifiberry"    # nombre del DAC, revisa con: python3 -m sounddevice

# Botones (BCM) segun la PCB, cada uno contra GND
BOTON_ARRIBA = 17
BOTON_ABAJO = 27
BOTON_IZQ = 22
BOTON_DER = 23
BOTON_ACEPTAR = 14
BOTON_REGRESAR = 15
BOTON_START = 5
BOTON_SELECT = 6
BOTON_SHIFT = 13
BOTON_CONTROL = 26

VOL_PASOS = 20
DB_PASO = 2

NEGRO = (0, 0, 0)
BLANCO = (200, 200, 200)
VERDE = (0, 190, 85)
CYAN = (0, 165, 185)
ROJO = (220, 50, 50)
GRIS = (70, 70, 70)
GRIS2 = (20, 20, 20)

CARATULA_H = 200
PANEL_H = HEIGHT - CARATULA_H

# Fuentes
def cargarFuente(tam):
    ruta = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    if os.path.exists(ruta):
        return ImageFont.truetype(ruta, tam)
    return ImageFont.load_default()

fChica = cargarFuente(12)
fMedia = cargarFuente(16)
fGrande = cargarFuente(20)

# Canciones del album
canciones = []
for nombre in sorted(os.listdir(CARPETA_ALBUM)):
    ext = os.path.splitext(nombre)[1].lower()
    if ext == ".flac" or ext == ".wav" or ext == ".mp3" or ext == ".ogg":
        canciones.append(os.path.join(CARPETA_ALBUM, nombre))

if len(canciones) == 0:
    print("No hay canciones en", CARPETA_ALBUM)
    sys.exit()

# Variables
bloque = 4096
actual = 0
archivo = None
salidaAudio = None
fs = 44100
total = 0
leidos = 0
sonando = True
finCancion = False

titulo = ""
artista = ""

gBajos = 1.0
gMedios = 1.0
gAltos = 1.0
dbBajos = 0
dbMedios = 0
dbAltos = 0
volPaso = 12
volumen = (volPaso / VOL_PASOS) ** 2
compensa = 1.0

# Control seleccionado con arriba/abajo: 0 pista, 1 bajos, 2 medios, 3 altos, 4 volumen
seleccion = 0
salir = False

nivelBajos = 0.0
nivelMedios = 0.0
nivelAltos = 0.0

original = numpy.zeros(bloque)
procesada = numpy.zeros(bloque)

# Procesar audio
def procesar(salida, frames, tiempo, estado):
    global memBajas, memAltas, leidos, finCancion, nivelBajos, nivelMedios, nivelAltos
    global original, procesada

    if sonando == False or finCancion == True:
        salida.fill(0)
        return

    x = archivo.read(frames, dtype="float32", always_2d=True)
    if len(x) < frames:
        finCancion = True
        salida.fill(0)
        return
    if x.shape[1] == 1:
        x = numpy.repeat(x, 2, axis=1)

    r = scipy.signal.sosfilt(pasaBajas, x, axis=0, zi=memBajas)
    bajos = r[0]
    memBajas = r[1]

    r = scipy.signal.sosfilt(pasaAltas, x, axis=0, zi=memAltas)
    altos = r[0]
    memAltas = r[1]

    medios = x - bajos - altos

    bajos = gBajos * bajos
    medios = gMedios * medios
    altos = gAltos * altos

    y = bajos + medios + altos
    y = y * compensa * volumen
    y = numpy.clip(y, -1, 1)

    salida[:] = y
    leidos = leidos + frames

    nivelBajos = numpy.sqrt(numpy.mean(bajos * bajos))
    nivelMedios = numpy.sqrt(numpy.mean(medios * medios))
    nivelAltos = numpy.sqrt(numpy.mean(altos * altos))

    original = x[:, 0] / 2 + x[:, 1] / 2
    procesada = y[:, 0] / 2 + y[:, 1] / 2

# Abrir una cancion
def abrirCancion(n):
    global actual, archivo, salidaAudio, fs, total, leidos, finCancion
    global pasaBajas, pasaAltas, memBajas, memAltas
    global titulo, artista

    if salidaAudio != None:
        salidaAudio.stop()
        salidaAudio.close()
    if archivo != None:
        archivo.close()

    actual = n
    archivo = soundfile.SoundFile(canciones[n])
    fs = archivo.samplerate
    total = archivo.frames
    leidos = 0
    finCancion = False

    pasaBajas = scipy.signal.butter(2, 250, "lowpass", fs=fs, output="sos")
    pasaAltas = scipy.signal.butter(2, 4000, "highpass", fs=fs, output="sos")
    memBajas = numpy.zeros((1, 2, 2))
    memAltas = numpy.zeros((1, 2, 2))

    titulo = os.path.splitext(os.path.basename(canciones[n]))[0]
    artista = "Desconocido"
    etiquetas = File(canciones[n], easy=True)
    if etiquetas != None and etiquetas.tags != None:
        if "title" in etiquetas.tags:
            titulo = etiquetas.tags["title"][0]
        if "artist" in etiquetas.tags:
            artista = etiquetas.tags["artist"][0]

    salidaAudio = sounddevice.OutputStream(samplerate=fs, channels=2, blocksize=bloque,
                                           callback=procesar, latency="high", device=DISPOSITIVO)
    salidaAudio.start()

# Controles
def actualizarGanancias():
    global gBajos, gMedios, gAltos, volumen, compensa
    gBajos = 10 ** (dbBajos / 20)
    gMedios = 10 ** (dbMedios / 20)
    gAltos = 10 ** (dbAltos / 20)
    volumen = (volPaso / VOL_PASOS) ** 2

    mayor = gBajos
    if gMedios > mayor:
        mayor = gMedios
    if gAltos > mayor:
        mayor = gAltos
    if mayor < 1:
        mayor = 1
    compensa = 1 / mayor

def limitar(valor, minimo, maximo):
    if valor < minimo:
        return minimo
    if valor > maximo:
        return maximo
    return valor

def cambiarPista(sentido):
    if sentido > 0:
        abrirCancion((actual + 1) % len(canciones))
    elif leidos / fs > 3:
        abrirCancion(actual)
    else:
        abrirCancion((actual - 1) % len(canciones))
    dibujarCaratula()

def cambiarControl(sentido):
    global dbBajos, dbMedios, dbAltos, volPaso
    if seleccion == 0:
        cambiarPista(sentido)
    elif seleccion == 1:
        dbBajos = limitar(dbBajos + sentido * DB_PASO, -12, 12)
    elif seleccion == 2:
        dbMedios = limitar(dbMedios + sentido * DB_PASO, -12, 12)
    elif seleccion == 3:
        dbAltos = limitar(dbAltos + sentido * DB_PASO, -12, 12)
    elif seleccion == 4:
        volPaso = limitar(volPaso + sentido, 0, VOL_PASOS)
    actualizarGanancias()

# Caratula
def buscarCaratula(ruta):
    etiquetas = File(ruta)
    if etiquetas != None and hasattr(etiquetas, "pictures") and len(etiquetas.pictures) > 0:
        return Image.open(io.BytesIO(etiquetas.pictures[0].data))
    carpeta = os.path.dirname(ruta)
    for nombre in ["cover.jpg", "folder.jpg", "front.jpg", "cover.png"]:
        p = os.path.join(carpeta, nombre)
        if os.path.exists(p):
            return Image.open(p)
    return None

def dibujarCaratula():
    img = Image.new("RGB", (WIDTH, CARATULA_H), NEGRO)
    d = ImageDraw.Draw(img)
    portada = buscarCaratula(canciones[actual])
    if portada == None:
        d.text((WIDTH // 2 - 50, CARATULA_H // 2), "SIN CARATULA", font=fMedia, fill=GRIS)
    else:
        lado = CARATULA_H - 10
        portada = portada.convert("RGB").resize((lado, lado))
        img.paste(portada, ((WIDTH - lado) // 2, 5))
    imagen_a_region(img, 0, 0)

# Panel de informacion y ecualizador
def dibujarBanda(d, y, nombre, nivel, db, numero):
    if seleccion == numero:
        d.text((0, y), ">" + nombre, font=fChica, fill=VERDE)
    else:
        d.text((8, y), nombre, font=fChica, fill=BLANCO)
    largo = 0
    if nivel > 0:
        largo = (20 * numpy.log10(nivel) + 60) / 60 * 180
    if largo < 0:
        largo = 0
    if largo > 180:
        largo = 180
    d.rectangle([70, y + 2, 250, y + 12], fill=GRIS)
    d.rectangle([70, y + 2, 70 + int(largo), y + 12], fill=VERDE)
    d.text((258, y), "%+d dB" % db, font=fChica, fill=CYAN)

def dibujarPanel():
    img = Image.new("RGB", (WIDTH, PANEL_H), GRIS2)
    d = ImageDraw.Draw(img)

    d.line([0, 0, WIDTH, 0], fill=CYAN)
    d.text((8, 4), titulo[:26], font=fGrande, fill=VERDE)
    d.text((8, 28), artista[:34], font=fMedia, fill=BLANCO)

    seg = int(leidos / fs)
    dur = int(total / fs)
    texto = "%02d:%02d / %02d:%02d   Pista %d/%d" % (seg // 60, seg % 60, dur // 60, dur % 60, actual + 1, len(canciones))
    if sonando == False:
        texto = texto + "   PAUSA"
    if seleccion == 0:
        d.text((0, 48), ">" + texto, font=fChica, fill=VERDE)
    else:
        d.text((8, 48), texto, font=fChica, fill=CYAN)

    d.rectangle([8, 66, WIDTH - 8, 70], fill=GRIS)
    if total > 0:
        d.rectangle([8, 66, 8 + int(leidos / total * (WIDTH - 16)), 70], fill=VERDE)

    # Senal original (gris) y procesada (rojo)
    arriba = 84
    alto = 100
    centro = arriba + alto // 2
    d.rectangle([8, arriba, WIDTH - 8, arriba + alto], outline=GRIS)
    d.line([8, centro, WIDTH - 8, centro], fill=GRIS)
    d.text((12, arriba + 2), "Original", font=fChica, fill=BLANCO)
    d.text((90, arriba + 2), "Procesada", font=fChica, fill=ROJO)

    puntosOriginal = []
    puntosProcesada = []
    for i in range(WIDTH - 16):
        x = 8 + i
        puntosOriginal.append((x, centro - original[i * 4] * (alto // 2)))
        puntosProcesada.append((x, centro - procesada[i * 4] * (alto // 2)))
    d.line(puntosOriginal, fill=BLANCO)
    d.line(puntosProcesada, fill=ROJO)

    # Nivel de cada banda
    dibujarBanda(d, 200, "BAJOS", nivelBajos, dbBajos, 1)
    dibujarBanda(d, 220, "MEDIOS", nivelMedios, dbMedios, 2)
    dibujarBanda(d, 240, "ALTOS", nivelAltos, dbAltos, 3)
    if seleccion == 4:
        d.text((0, 260), ">VOL", font=fChica, fill=VERDE)
    else:
        d.text((8, 260), "VOL", font=fChica, fill=BLANCO)
    d.rectangle([70, 262, 250, 272], fill=GRIS)
    d.rectangle([70, 262, 70 + int(volPaso / VOL_PASOS * 180), 272], fill=CYAN)
    d.text((258, 260), "%d%%" % (volPaso * 100 // VOL_PASOS), font=fChica, fill=CYAN)

    imagen_a_region(img, 0, CARATULA_H)

# Acciones de cada boton
def accion(pin):
    global seleccion, sonando, dbBajos, dbMedios, dbAltos
    if pin == BOTON_ARRIBA:
        seleccion = (seleccion - 1) % 5
    elif pin == BOTON_ABAJO:
        seleccion = (seleccion + 1) % 5
    elif pin == BOTON_IZQ:
        cambiarControl(-1)
    elif pin == BOTON_DER:
        cambiarControl(1)
    elif pin == BOTON_ACEPTAR:
        sonando = not sonando
    elif pin == BOTON_REGRESAR:
        abrirCancion(actual)
        dibujarCaratula()
    elif pin == BOTON_SELECT:
        cambiarPista(-1)
    elif pin == BOTON_START:
        cambiarPista(1)
    elif pin == BOTON_SHIFT:
        dbBajos = 0
        dbMedios = 0
        dbAltos = 0
        actualizarGanancias()

# Principal
def main():
    global salir

    pines = [BOTON_ARRIBA, BOTON_ABAJO, BOTON_IZQ, BOTON_DER, BOTON_ACEPTAR,
             BOTON_REGRESAR, BOTON_START, BOTON_SELECT, BOTON_SHIFT, BOTON_CONTROL]
    antes = []
    ultimo = []
    for i in range(len(pines)):
        GPIO.setup(pines[i], GPIO.IN, pull_up_down=GPIO.PUD_UP)
        antes.append(False)
        ultimo.append(0)

    init()
    fill(rgb(0, 0, 0))
    actualizarGanancias()
    abrirCancion(0)
    dibujarCaratula()
    print("Reproduciendo. Manten CONTROL 2 segundos para salir.")

    ultimoPanel = 0
    while salir == False:
        ahora = time.time()

        if finCancion == True:
            abrirCancion((actual + 1) % len(canciones))
            dibujarCaratula()

        for i in range(len(pines)):
            presionado = GPIO.input(pines[i]) == GPIO.LOW

            # Recien presionado
            if presionado == True and antes[i] == False and ahora - ultimo[i] > 0.15:
                ultimo[i] = ahora
                accion(pines[i])
                ultimoPanel = 0

            # Izq/Der se repiten si se mantienen (menos al cambiar de pista)
            if presionado == True and antes[i] == True and ahora - ultimo[i] > 0.3:
                if (pines[i] == BOTON_IZQ or pines[i] == BOTON_DER) and seleccion != 0:
                    ultimo[i] = ahora
                    accion(pines[i])
                    ultimoPanel = 0

            # Control mantenido 2 segundos = salir
            if presionado == True and pines[i] == BOTON_CONTROL and ahora - ultimo[i] > 2:
                salir = True

            antes[i] = presionado

        if ahora - ultimoPanel > 0.2:
            dibujarPanel()
            ultimoPanel = ahora

        time.sleep(0.01)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCerrando...")
    finally:
        if salidaAudio != None:
            salidaAudio.stop()
        fill(rgb(0, 0, 0))
        cleanup()