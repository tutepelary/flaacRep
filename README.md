# Reproductor FLAC – Raspberry Pi Zero 2 W

Reproductor de música con pantalla TFT 3.5" (ST7796S, 320x480, SPI) y DAC PCM5102 (I2S).

## Hardware
| Módulo | Pines (BCM) |
|---|---|
| Pantalla SCL/SDA/CS | GPIO11 / GPIO10 / GPIO8 (SPI0) |
| Pantalla DC / RST / BL | GPIO4 / GPIO16 / GPIO12 |
| DAC BCK / LRCK / DIN | GPIO18 / GPIO19 / GPIO21 |
| Botones | ARRIBA 17, ABAJO 27, IZQ 22, DER 23, REGRESAR 24, ACEPTAR 25 |

## Configuración (`/boot/firmware/config.txt`)
```
dtparam=spi=on
dtparam=audio=off
dtoverlay=hifiberry-dac
```

## Instalación
```bash
sudo apt install python3-spidev python3-rpi-lgpio python3-numpy python3-pil mpv libmpv2 python3-venv
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install mutagen python-mpv
```

## Uso
```bash
python pantalla.py      # prueba de pantalla
python reproductor.py   # reproductor
```
