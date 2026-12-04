#!/usr/bin/env python3
"""
Reproductor FLAC para Raspberry Pi Zero 2 W
Pantalla ST7796S (SPI) + DAC PCM5102 (I2S) + teclado por SSH.
"""
import os
import sys
import tty
import glob
import time
import math
import select
import termios

from PIL import Image, ImageDraw, ImageFont
from mutagen import File
import mpv

from pantalla import (init, imagen_a_pantalla, imagen_a_region, fill, rgb,
                      cleanup, WIDTH, HEIGHT)

# ─────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────
CARPETA_MUSICA = "/home/tute/musica/MusicFlac"
AUDIO_DEVICE   = "alsa/hw:CARD=sndrpihifiberry,DEV=0"   # revisa con: aplay -L
FORMATOS       = ('.flac', '.mp3', '.wav', '.aiff', '.ogg', '.m4a')

C_NEGRO  = (0,   0,   0)
C_BLANCO = (200, 200, 200)
C_VERDE  = (0,   190, 85)
C_CYAN   = (0,   165, 185)
C_GRIS   = (70,  70,  70)
C_GRIS2  = (14,  14,  14)

INFO_H = 130                 # alto del panel inferior de información
PASOS_MAX = 20

# ─────────────────────────────────────────
# FUENTES
# ─────────────────────────────────────────
def cargar_fuente(tam):
    candidatos = (glob.glob("/usr/share/fonts/truetype/terminus/*.ttf") +
                  glob.glob("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"))
    for ruta in candidatos:
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            pass
    return ImageFont.load_default()

fnt_small = cargar_fuente(12)
fnt_med   = cargar_fuente(16)
fnt_big   = cargar_fuente(20)

# ─────────────────────────────────────────
# ESTADO
# ─────────────────────────────────────────
estado = {
    "pantalla":         "albumes",   # albumes | canciones | reproduciendo
    "album_idx":        0,           # álbum seleccionado en la lista
    "sel_cancion":      0,           # canción seleccionada en la lista
    "album_actual":     None,        # álbum que suena
    "cancion_idx":      0,           # canción que suena
    "reproduciendo":    False,
    "scroll_albumes":   0,
    "scroll_canciones": 0,
    "volumen":          14,
    "redibujar":        True,        # redibujo completo
    "info_dirty":       False,       # solo panel de información
    "fin_pista":        False,
    "salir":            False,
}

# ─────────────────────────────────────────
# ÁLBUMES
# ─────────────────────────────────────────
def cargar_albumes():
    albumes = {}
    for raiz, _, archivos in os.walk(CARPETA_MUSICA):
        canciones = sorted(os.path.join(raiz, f) for f in archivos
                           if f.lower().endswith(FORMATOS))
        if canciones:
            albumes[os.path.basename(raiz)] = canciones
    return dict(sorted(albumes.items()))

albumes         = cargar_albumes()
nombres_albumes = list(albumes.keys())

# ─────────────────────────────────────────
# AUDIO
# ─────────────────────────────────────────
def paso_a_volumen(paso):
    if paso <= 0:
        return 0
    db = 20 * math.log10(paso / PASOS_MAX)
    return round(max(0, (db + 40) / 40 * 100), 1)

player = mpv.MPV(ao="alsa", audio_device=AUDIO_DEVICE,
                 gapless_audio=True, vid="no")
player.volume = paso_a_volumen(estado["volumen"])

@player.event_callback('end-file')
def _end_file(evento):
    try:
        razon = str(evento.as_dict().get('reason', '')).lower()
    except Exception:
        razon = ''
    if 'eof' in razon:
        estado["fin_pista"] = True

def cambiar_volumen(delta):
    estado["volumen"] = min(PASOS_MAX, max(0, estado["volumen"] + delta))
    player.volume = paso_a_volumen(estado["volumen"])
    estado["info_dirty"] = True

def tiempo_actual():
    try:
        return (player.time_pos or 0), (player.duration or 0)
    except Exception:
        return 0, 0

# ─────────────────────────────────────────
# METADATA
# ─────────────────────────────────────────
def get_metadata(ruta):
    titulo = os.path.splitext(os.path.basename(ruta))[0]
    artista = album = "Desconocido"
    try:
        f = File(ruta, easy=True)
        if f and f.tags:
            titulo  = str(f.tags.get("title",  [titulo])[0])
            artista = str(f.tags.get("artist", [artista])[0])
            album   = str(f.tags.get("album",  [album])[0])
    except Exception:
        pass
    return titulo, artista, album

# ─────────────────────────────────────────
# RENDER
# ─────────────────────────────────────────
def render_info(ruta):
    """Panel inferior (WIDTH x INFO_H)."""
    img = Image.new("RGB", (WIDTH, INFO_H), C_GRIS2)
    draw = ImageDraw.Draw(img)
    canciones = albumes[estado["album_actual"]]
    titulo, artista, album_meta = get_metadata(ruta)
    pos, dur = tiempo_actual()

    pos_str = f"{int(pos // 60):02d}:{int(pos % 60):02d}"
    dur_str = f"{int(dur // 60):02d}:{int(dur % 60):02d}"
    ico = ">" if estado["reproduciendo"] else "||"

    draw.line([0, 0, WIDTH, 0], fill=C_CYAN, width=1)
    draw.text((6, 6),  titulo[:28],      font=fnt_big,   fill=C_VERDE)
    draw.text((6, 30), artista[:35],     font=fnt_med,   fill=C_BLANCO)
    draw.text((6, 50), album_meta[:35],  font=fnt_small, fill=C_GRIS)
    draw.text((6, 66),
              f"{ico}  {pos_str} / {dur_str}  |  Pista {estado['cancion_idx'] + 1}/{len(canciones)}",
              font=fnt_small, fill=C_CYAN)

    barra_w = WIDTH - 12
    draw.rectangle([6, 82, 6 + barra_w, 88], fill=C_GRIS)
    if dur > 0:
        draw.rectangle([6, 82, 6 + int(pos / dur * barra_w), 88], fill=C_VERDE)

    vol_w = int(estado["volumen"] / PASOS_MAX * (WIDTH - 60))
    draw.text((6, 96), "VOL", font=fnt_small, fill=C_GRIS)
    draw.rectangle([34, 98, 34 + WIDTH - 60, 104], fill=C_GRIS)
    draw.rectangle([34, 98, 34 + vol_w, 104], fill=C_CYAN)
    draw.text((WIDTH - 50, 96), f"{int(paso_a_volumen(estado['volumen']))}%",
              font=fnt_small, fill=C_GRIS)
    return img

def render_lista(titulo_header, items, idx_sel, scroll):
    canvas = Image.new("RGB", (WIDTH, HEIGHT), C_NEGRO)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, WIDTH, 28], fill=C_GRIS2)
    draw.text((6, 6), titulo_header, font=fnt_med, fill=C_CYAN)
    draw.line([0, 28, WIDTH, 28], fill=C_CYAN, width=1)

    ITEM_H = 22
    visible = (HEIGHT - 50) // ITEM_H
    if idx_sel >= scroll + visible:
        scroll = idx_sel - visible + 1
    elif idx_sel < scroll:
        scroll = idx_sel

    for i, item in enumerate(items[scroll:scroll + visible]):
        y = 30 + i * ITEM_H
        if i + scroll == idx_sel:
            draw.rectangle([0, y, WIDTH, y + ITEM_H], fill=C_GRIS2)
            draw.text((6, y + 4), f"> {item[:30]}", font=fnt_med, fill=C_VERDE)
        else:
            draw.text((6, y + 4), f"  {item[:30]}", font=fnt_med, fill=C_BLANCO)

    draw.line([0, HEIGHT - 18, WIDTH, HEIGHT - 18], fill=C_GRIS, width=1)
    draw.text((4, HEIGHT - 16), "W/S Navegar  Enter Abrir  B Volver", font=fnt_small, fill=C_GRIS)
    return canvas, scroll

def dibujar():
    p = estado["pantalla"]
    if p == "albumes":
        canvas, estado["scroll_albumes"] = render_lista(
            f"ALBUMES ({len(nombres_albumes)})", nombres_albumes,
            estado["album_idx"], estado["scroll_albumes"])
        imagen_a_pantalla(canvas)
    elif p == "canciones":
        album = nombres_albumes[estado["album_idx"]]
        nombres_c = [os.path.splitext(os.path.basename(r))[0] for r in albumes[album]]
        canvas, estado["scroll_canciones"] = render_lista(
            album[:28], nombres_c, estado["sel_cancion"], estado["scroll_canciones"])
        imagen_a_pantalla(canvas)
    elif p == "reproduciendo":
        ruta = albumes[estado["album_actual"]][estado["cancion_idx"]]
        canvas = Image.new("RGB", (WIDTH, HEIGHT), C_NEGRO)
        canvas.paste(render_info(ruta), (0, HEIGHT - INFO_H))
        imagen_a_pantalla(canvas)

def dibujar_info():
    ruta = albumes[estado["album_actual"]][estado["cancion_idx"]]
    imagen_a_region(render_info(ruta), 0, HEIGHT - INFO_H)

# ─────────────────────────────────────────
# REPRODUCCIÓN
# ─────────────────────────────────────────
def reproducir_cancion(album, idx):
    estado["album_actual"]  = album
    estado["cancion_idx"]   = idx
    estado["reproduciendo"] = True
    estado["pantalla"]      = "reproduciendo"
    estado["fin_pista"]     = False
    estado["redibujar"]     = True
    player.pause = False
    player.play(albumes[album][idx])

def siguiente():
    album = estado["album_actual"]
    reproducir_cancion(album, (estado["cancion_idx"] + 1) % len(albumes[album]))

def anterior():
    album = estado["album_actual"]
    pos, _ = tiempo_actual()
    if pos > 3:
        player.seek(0, reference="absolute")
    else:
        reproducir_cancion(album, (estado["cancion_idx"] - 1) % len(albumes[album]))

def pausa():
    estado["reproduciendo"] = not estado["reproduciendo"]
    player.pause = not estado["reproduciendo"]
    estado["info_dirty"] = True

# ─────────────────────────────────────────
# ACCIONES (teclado y botones comparten esto)
# ─────────────────────────────────────────
def accion(a):
    p = estado["pantalla"]

    if a in ("arriba", "abajo"):
        d = -1 if a == "arriba" else 1
        if p == "albumes":
            estado["album_idx"] = min(len(nombres_albumes) - 1, max(0, estado["album_idx"] + d))
            estado["redibujar"] = True
        elif p == "canciones":
            n = len(albumes[nombres_albumes[estado["album_idx"]]])
            estado["sel_cancion"] = min(n - 1, max(0, estado["sel_cancion"] + d))
            estado["redibujar"] = True
        elif p == "reproduciendo":
            cambiar_volumen(-d)          # arriba = subir volumen

    elif a == "aceptar":
        if p == "albumes":
            estado["sel_cancion"] = 0
            estado["scroll_canciones"] = 0
            estado["pantalla"] = "canciones"
            estado["redibujar"] = True
        elif p == "canciones":
            reproducir_cancion(nombres_albumes[estado["album_idx"]], estado["sel_cancion"])
        elif p == "reproduciendo":
            pausa()

    elif a == "atras":
        if p == "canciones":
            estado["pantalla"] = "albumes"
            estado["redibujar"] = True
        elif p == "reproduciendo":
            estado["pantalla"] = "canciones"
            estado["redibujar"] = True

    elif a == "der" and p == "reproduciendo":
        siguiente()
    elif a == "izq" and p == "reproduciendo":
        anterior()
    elif a == "vol+":
        cambiar_volumen(+1)
    elif a == "vol-":
        cambiar_volumen(-1)
    elif a == "pausa" and estado["album_actual"]:
        pausa()
    elif a == "salir":
        estado["salir"] = True

TECLAS = {
    'w': "arriba", 's': "abajo", '\n': "aceptar", '\r': "aceptar",
    'b': "atras", 'a': "izq", 'd': "der",
    '+': "vol+", '-': "vol-", ' ': "pausa", 'q': "salir",
}

def leer_teclado():
    if sys.stdin.isatty() and select.select([sys.stdin], [], [], 0)[0]:
        return TECLAS.get(sys.stdin.read(1))
    return None

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    if not nombres_albumes:
        print(f"No se encontró música en {CARPETA_MUSICA}")
        return

    init()
    fill(rgb(0, 0, 0))
    print("Reproductor iniciado — W/S navegar, Enter aceptar, B volver, A/D anterior/siguiente, +/- volumen, Espacio pausa, Q salir")

    ultimo_info = 0
    while not estado["salir"]:
        ahora = time.time()

        # Auto avance al terminar la pista
        if estado["fin_pista"] and estado["album_actual"]:
            estado["fin_pista"] = False
            siguiente()

        # Entradas
        a = leer_teclado()
        if a:
            accion(a)

        # Dibujo
        if estado["redibujar"]:
            estado["redibujar"] = False
            estado["info_dirty"] = False
            dibujar()
            ultimo_info = time.time()
        elif estado["pantalla"] == "reproduciendo" and (
                estado["info_dirty"] or ahora - ultimo_info >= 1.0):
            estado["info_dirty"] = False
            dibujar_info()
            ultimo_info = time.time()

        time.sleep(0.02)

if __name__ == "__main__":
    fd = sys.stdin.fileno() if sys.stdin.isatty() else None
    ajustes_term = termios.tcgetattr(fd) if fd is not None else None
    try:
        if fd is not None:
            tty.setcbreak(fd)
        main()
    except KeyboardInterrupt:
        print("\nCerrando...")
    finally:
        if ajustes_term is not None:
            termios.tcsetattr(fd, termios.TCSADRAIN, ajustes_term)
        try:
            player.terminate()
        except Exception:
            pass
        try:
            fill(rgb(0, 0, 0))
        except Exception:
            pass
        cleanup()