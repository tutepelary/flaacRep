# Reproductor FLAC con ecualizador – Raspberry Pi

Reproductor de música portátil con pantalla TFT 3.5" (ST7796S, 320x480, SPI), DAC PCM5102 (I2S), ecualizador de 3 bandas y 10 botones estilo Game Boy.

- Probado en **Raspberry Pi 4**. La PCB (DacMicro + GameBoyflac) está diseñada para una **Raspberry Pi Zero 2 W** montada boca abajo.
- Código en Python simple, sin interfaz gráfica de escritorio: todo se dibuja directo en la pantalla por SPI.

## Archivos

| Archivo | Qué hace |
|---|---|
| `pantalla.py` | Driver de la pantalla ST7796S: inicialización, colores, rectángulos e imágenes. Si lo corres solo, hace una prueba de colores. |
| `album_ecualizador.py` | Reproduce un álbum con ecualizador de 3 bandas. Muestra la carátula, la información de la canción, la señal original y la procesada, y el nivel de cada banda. Se controla con los 10 botones. |
| `reproductor.py` | Reproductor con lista de álbumes y canciones, usando mpv. Muestra la carátula en ASCII a color o como imagen real. No tiene ecualizador. |
| `ecualizador.py` | Ecualizador original para PC: abre un `.wav` y muestra la señal en tiempo real con matplotlib. |

## Hardware

- Raspberry Pi 4 (o Zero 2 W con la PCB)
- Pantalla TFT 3.5" ST7796S, SPI
- DAC GY-PCM5102, I2S
- 10 push buttons de 6 mm
- Fuente de 5 V y 3 A (USB-C para la Pi 4)

## Conexiones

Numeración BCM, con el pin físico entre paréntesis. Así están ruteadas en la PCB.

### Pantalla ST7796S (SPI)
| Pantalla | GPIO (pin) |
|---|---|
| SCL (es SCLK, no I2C) | GPIO11 (23) |
| SDA (es MOSI, no I2C) | GPIO10 (19) |
| CS | GPIO8 (24) |
| DC | **GPIO2 (3)** |
| RST | GPIO16 (36) |
| BL | GPIO12 (32) |
| VCC / GND | 3.3 V (1 o 17) o 5 V si el módulo lo acepta / GND |

### DAC PCM5102 (I2S)
| DAC | GPIO (pin) |
|---|---|
| BCK | GPIO18 (12) |
| LRCK | GPIO19 (35) |
| DIN | GPIO21 (40) |
| SCK | GND |
| VIN / GND | 5 V (2 o 4) / GND |

### Botones (cada uno contra GND, sin resistencias)
| Botón | GPIO (pin) | Función en `album_ecualizador.py` |
|---|---|---|
| ARRIBA | GPIO17 (11) | Elegir control (Pista, Bajos, Medios, Altos, Vol) |
| ABAJO | GPIO27 (13) | Elegir control |
| IZQ | GPIO22 (15) | Bajar el valor del control (se repite si se mantiene) |
| DER | GPIO23 (16) | Subir el valor del control (se repite si se mantiene) |
| ACEPTAR | GPIO14 (8) | Pausa |
| REGRESAR | GPIO15 (10) | Reiniciar la canción |
| SELECT | GPIO6 (31) | Canción anterior |
| START | GPIO5 (29) | Canción siguiente |
| SHIFT | GPIO13 (33) | Ecualizador plano (todo a 0 dB) |
| CONTROL | GPIO26 (37) | Mantener 2 s: salir |

GPIO4 (7) está reservado como **PiFm** en la PCB; el código actual no lo usa.

### Alimentación

Todo se alimenta de la Raspberry: no se necesita otra fuente.

| Parte | Consumo aprox. | De dónde |
|---|---|---|
| Raspberry Pi 4 | 0.6–1.3 A | Fuente USB-C |
| Pantalla con retroiluminación | ~100 mA | 3.3 V o 5 V |
| DAC | ~20 mA | 5 V |
| Botones | casi nada | — |

Usa una fuente buena de **5 V y 3 A**. Para revisar que no le falte energía, corre `vcgencmd get_throttled`: debe responder `throttled=0x0`.

## Configuración del sistema

Edita el archivo de configuración:

```bash
sudo nano /boot/firmware/config.txt
```

Agrega al final (o quita el `#` si ya existen):

```
dtparam=spi=on
dtparam=audio=off
dtoverlay=hifiberry-dac
```

Revisa también que **no** estén activas estas dos cosas:

- **I2C** (`dtparam=i2c_arm=on`): GPIO2 es el DC de la pantalla. Si la línea existe, bórrala o ponle `#`.
- **Puerto serie**: GPIO14 y GPIO15 son ACEPTAR y REGRESAR. Corre `sudo raspi-config` → *Interface Options* → *Serial Port* y responde **No** a las dos preguntas.

Guarda con Ctrl+O y Enter, sal con Ctrl+X, y reinicia con `sudo reboot`.

## Instalación

### 1. Paquetes del sistema

```bash
sudo apt update
sudo apt install python3-venv python3-spidev python3-rpi-lgpio python3-numpy python3-scipy \
                 python3-pil python3-mutagen libsndfile1 libportaudio2 mpv libmpv2 fonts-dejavu-core
```

`python3-rpi-lgpio` reemplaza a `python3-rpi.gpio`: instala solo uno de los dos. Si ya tienes `RPi.GPIO` funcionando, no hace falta cambiarlo.

### 2. Entorno virtual (`.venv`)

**Sí se ocupa.** En Raspberry Pi OS Bookworm, `pip install` fuera de un entorno virtual marca el error `externally-managed-environment`.

Desde la carpeta del proyecto:

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install soundfile sounddevice python-mpv
```

- Usa `--system-site-packages` para que el venv vea numpy, scipy, spidev y GPIO del sistema. Compilarlos con pip en la Raspberry tarda horas.
- Cuando el venv está activo, aparece `(.venv)` al inicio de la línea.
- Actívalo con `source .venv/bin/activate` cada vez que abras una terminal nueva.
- Para salir del venv: `deactivate`.
- **No corras el programa con `sudo`**: `sudo` usa el Python del sistema y no ve lo que instalaste en el venv. Si sale error de permisos, agrega tu usuario a los grupos y reinicia:

```bash
sudo usermod -aG spi,gpio,audio $USER
```

### 3. Revisar el DAC

```bash
python3 -m sounddevice
```

Debe aparecer un dispositivo con **hifiberry** en el nombre. Si sale con otro nombre, cambia `DISPOSITIVO` dentro de `album_ecualizador.py`.

## Uso

```bash
source .venv/bin/activate

python3 pantalla.py                                                       # prueba de pantalla
python3 album_ecualizador.py "/home/tute/musica/MusicFlac/NombreDelAlbum"  # álbum con ecualizador
python3 reproductor.py                                                    # reproductor con lista de álbumes
```

## Música

Cada álbum va en su propia carpeta:

```
MusicFlac/
└── NombreDelAlbum/
    ├── cover.jpg
    ├── 01 Primera cancion.flac
    ├── 02 Segunda cancion.flac
    └── ...
```

- Las canciones suenan en orden alfabético por nombre de archivo, así que el número al inicio mantiene el orden del álbum.
- **Formatos** de `album_ecualizador.py`: FLAC, WAV, MP3 y OGG (M4A no).
- **Título y artista** se leen de las etiquetas `TITLE` y `ARTIST`. Si no existen, se usa el nombre del archivo y "Desconocido".
- **Carátula**: primero busca la imagen incrustada en el FLAC y luego un `cover.jpg`, `folder.jpg`, `front.jpg` o `cover.png` en la carpeta.
- Para editar etiquetas: **Mp3tag** o **MusicBrainz Picard** en la PC, o `metaflac` en la Pi (`sudo apt install flac`).

## Consideraciones

- **Los nombres SCL/SDA de la pantalla engañan**: es SPI, no I2C. Van a SCLK (GPIO11) y MOSI (GPIO10).
- **Los conectores J1 (placa de botones) y J5 (placa principal) tienen distinto orden.** Conecta cada cable por nombre (ACEPTAR con ACEPTAR, etc.), no en línea recta. El pin 1 del J1 de botones es GND.
- **El J5 no lleva alimentación para la pantalla**: VCC y GND deben salir de otro conector (J2 o los pines de la Pi).
- **La huella de la PCB es para una Pi Zero boca abajo.** Si pruebas con la Pi 4 usando jumpers, guíate por el número de pin, no por la posición.
- **`reproductor.py` todavía usa los pines viejos** de ACEPTAR (25) y REGRESAR (24). Para usarlo con la PCB, cámbialos a 14 y 15 en el diccionario `BOTONES`.
- **`album_ecualizador.py` no usa mpv**, porque mpv no deja aplicar filtros propios ni leer la señal. El audio se lee con `soundfile`, pasa por los filtros y sale al DAC con `sounddevice`.
- **Si el audio se entrecorta**, la Pi no alcanza a dibujar y procesar a la vez. Cambia `0.2` por `0.4` en `if ahora - ultimoPanel > 0.2:`, o sube `bloque` a `8192`.
- **La señal procesada se ve más chica que la original** porque ya lleva aplicados el volumen y la compensación que evita la saturación.
- **No conectes ni desconectes cables con la Pi encendida**, y nunca lleves 5 V a un pin GPIO.

## Futuras mejoras

- Pantalla de selección de álbumes en `album_ecualizador.py`, para no escribir la ruta (ya existe un prototipo en `Proy.py`).
- Leer la carátula incrustada en MP3 y M4A.
- Ecualizador de más bandas y presets (Rock, Pop, Bass boost…).
- Guardar el volumen y el ecualizador al salir, para recuperarlos la próxima vez.
- Arranque automático al encender la Pi con un servicio de `systemd`.
- Transmisión de FM por GPIO4 (PiFm).
- Apagar la retroiluminación tras un tiempo sin usar, para ahorrar energía.
- Versión portátil con batería y cargador.