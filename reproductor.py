#!/usr/bin/env python3
"""
Reproductor FLAC para Raspberry Pi Zero 2 W
Pantalla ST7796S (SPI) + teclado por SSH.
"""
import os
import glob
import time

from PIL import Image, ImageDraw, ImageFont

from pantalla import (init, imagen_a_pantalla, fill, rgb,
                      cleanup, WIDTH, HEIGHT)

# ─────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────
CARPETA_MUSICA = "/home/tute/musica/MusicFlac"
FORMATOS       = ('.flac', '.mp3', '.wav', '.aiff', '.ogg', '.m4a')

C_NEGRO  = (0,   0,   0)
C_BLANCO = (200, 200, 200)
C_VERDE  = (0,   190, 85)
C_CYAN   = (0,   165, 185)
C_GRIS   = (70,  70,  70)
C_GRIS2  = (14,  14,  14)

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
    "scroll_albumes":   0,
    "redibujar":        True,        # redibujo completo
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
# RENDER
# ─────────────────────────────────────────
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

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    if not nombres_albumes:
        print(f"No se encontró música en {CARPETA_MUSICA}")
        return

    init()
    fill(rgb(0, 0, 0))
    print("Reproductor iniciado — Ctrl+C para salir")

    while not estado["salir"]:
        # Dibujo
        if estado["redibujar"]:
            estado["redibujar"] = False
            dibujar()

        time.sleep(0.02)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCerrando...")
    finally:
        try:
            fill(rgb(0, 0, 0))
        except Exception:
            pass
        cleanup()