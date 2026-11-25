"""
Driver mínimo para pantalla TFT 3.5" ST7796S (320x480, SPI) en Raspberry Pi.

Pines (BCM), según esquemático:
    SCL -> GPIO11 (SCLK)   SDA -> GPIO10 (MOSI)   CS -> GPIO8 (CE0, lo maneja spidev)
    DC  -> GPIO4           RST -> GPIO16          BL  -> GPIO12
"""
import time
import spidev
import RPi.GPIO as GPIO

try:
    import numpy as np
except ImportError:
    np = None

# ─────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────
PIN_BL  = 12
PIN_DC  = 4
PIN_RST = 16      # esquemático: GPIO16 (GPIO7 es CE1 del nRF905)
# CS = GPIO8 / CE0: lo controla spidev, NO configurarlo con RPi.GPIO

WIDTH  = 320
HEIGHT = 480

SPI_HZ    = 32_000_000   # si ves basura en pantalla, baja a 24_000_000 o 16_000_000
MADCTL    = 0x48         # orientación + orden de color. Si rojo/azul salen invertidos prueba 0x40
BRILLO    = 60           # retroiluminación 0-100 (menos = más oscuro)
INVERSION = False        # si los colores salen "negativos" (fondo blanco), ponlo en False; si salen pálidos, True

# ─────────────────────────────────────────
# INIT HARDWARE
# ─────────────────────────────────────────
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
for _pin in (PIN_BL, PIN_DC, PIN_RST):
    GPIO.setup(_pin, GPIO.OUT)
_pwm = GPIO.PWM(PIN_BL, 1000)
_pwm.start(BRILLO)

def set_brillo(pct):
    """Cambia el brillo de la pantalla (0-100)."""
    _pwm.ChangeDutyCycle(max(0, min(100, pct)))

spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = SPI_HZ
spi.mode = 0

# ─────────────────────────────────────────
# FUNCIONES BÁSICAS
# ─────────────────────────────────────────
def cmd(c):
    GPIO.output(PIN_DC, GPIO.LOW)
    spi.writebytes2(bytes([c]))

def data(d):
    GPIO.output(PIN_DC, GPIO.HIGH)
    if isinstance(d, int):
        d = [d]
    spi.writebytes2(bytes(d))

def reset():
    GPIO.output(PIN_RST, GPIO.HIGH); time.sleep(0.1)
    GPIO.output(PIN_RST, GPIO.LOW);  time.sleep(0.1)
    GPIO.output(PIN_RST, GPIO.HIGH); time.sleep(0.2)

def init():
    """Secuencia de inicialización típica del ST7796S."""
    reset()
    cmd(0x01); time.sleep(0.15)              # Software reset
    cmd(0x11); time.sleep(0.12)              # Sleep out
    cmd(0xF0); data(0xC3)                    # Habilitar comandos extendidos
    cmd(0xF0); data(0x96)
    cmd(0x36); data(MADCTL)                  # Orientación / BGR
    cmd(0x3A); data(0x55)                    # 16 bit RGB565
    cmd(0xB4); data(0x01)                    # Inversión por columna
    cmd(0xB6); data([0x80, 0x02, 0x3B])      # Display function control
    cmd(0xE8); data([0x40, 0x8A, 0x00, 0x00, 0x29, 0x19, 0xA5, 0x33])
    cmd(0xC1); data(0x06)                    # Power control 2
    cmd(0xC2); data(0xA7)                    # Power control 3
    cmd(0xC5); data(0x18); time.sleep(0.12)  # VCOM
    cmd(0xE0); data([0xF0, 0x09, 0x0B, 0x06, 0x04, 0x15, 0x2F,
                     0x54, 0x42, 0x3C, 0x17, 0x14, 0x18, 0x1B])  # Gamma +
    cmd(0xE1); data([0xE0, 0x09, 0x0B, 0x06, 0x04, 0x03, 0x2B,
                     0x43, 0x42, 0x3B, 0x16, 0x14, 0x17, 0x1B])  # Gamma -
    time.sleep(0.12)
    cmd(0xF0); data(0x3C)                    # Deshabilitar comandos extendidos
    cmd(0xF0); data(0x69)
    time.sleep(0.12)
    cmd(0x21 if INVERSION else 0x20)         # Inversión de pantalla
    cmd(0x29); time.sleep(0.05)              # Display on

# ─────────────────────────────────────────
# FUNCIONES DE DIBUJO
# ─────────────────────────────────────────
def set_window(x0, y0, x1, y1):
    cmd(0x2A); data([x0 >> 8, x0 & 0xFF, x1 >> 8, x1 & 0xFF])
    cmd(0x2B); data([y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF])
    cmd(0x2C)

def _write_pixels(buf):
    GPIO.output(PIN_DC, GPIO.HIGH)
    spi.writebytes2(buf)   # writebytes2 parte el buffer solo si excede el límite de spidev

def rgb(r, g, b):
    """Convierte RGB888 a RGB565 [hi, lo]"""
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return [c >> 8, c & 0xFF]

def fill(color):
    """Llena toda la pantalla con un color RGB565 [hi, lo]"""
    set_window(0, 0, WIDTH - 1, HEIGHT - 1)
    _write_pixels(bytes(color) * (WIDTH * HEIGHT))

def rect(x0, y0, x1, y1, color):
    """Dibuja un rectángulo relleno"""
    set_window(x0, y0, x1, y1)
    _write_pixels(bytes(color) * ((x1 - x0 + 1) * (y1 - y0 + 1)))

def pixel(x, y, color):
    set_window(x, y, x, y)
    _write_pixels(bytes(color))

def _rgb565_bytes(img):
    """Convierte una imagen PIL RGB a bytes RGB565 (big endian)."""
    if np is not None:
        a = np.asarray(img, dtype=np.uint16)
        c = ((a[:, :, 0] & 0xF8) << 8) | ((a[:, :, 1] & 0xFC) << 3) | (a[:, :, 2] >> 3)
        return c.astype(">u2").tobytes()
    buf = bytearray()  # fallback lento sin numpy
    for r, g, b in img.getdata():
        c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        buf.append(c >> 8)
        buf.append(c & 0xFF)
    return bytes(buf)

def imagen_a_pantalla(img):
    """Manda una imagen PIL a la pantalla completa."""
    img = img.convert("RGB")
    if img.size != (WIDTH, HEIGHT):
        img = img.resize((WIDTH, HEIGHT))
    set_window(0, 0, WIDTH - 1, HEIGHT - 1)
    _write_pixels(_rgb565_bytes(img))

def imagen_a_region(img, x0, y0):
    """Manda una imagen PIL solo a una región (esquina superior izquierda x0,y0)."""
    img = img.convert("RGB")
    w, h = img.size
    set_window(x0, y0, x0 + w - 1, y0 + h - 1)
    _write_pixels(_rgb565_bytes(img))

def cleanup():
    _pwm.stop()
    GPIO.output(PIN_BL, GPIO.LOW)
    spi.close()
    GPIO.cleanup()

# ─────────────────────────────────────────
# PRUEBA
# ─────────────────────────────────────────
if __name__ == "__main__":
    init()

    print("Negro");   fill(rgb(0, 0, 0));       time.sleep(1)
    print("Rojo");    fill(rgb(255, 0, 0));     time.sleep(1)
    print("Verde");   fill(rgb(0, 255, 0));     time.sleep(1)
    print("Azul");    fill(rgb(0, 0, 255));     time.sleep(1)
    print("Blanco");  fill(rgb(255, 255, 255)); time.sleep(1)

    fill(rgb(0, 0, 0))
    rect(10,  10,  150, 150, rgb(255, 0,   0))    # rojo
    rect(160, 10,  310, 150, rgb(0,   255, 0))    # verde
    rect(10,  160, 150, 310, rgb(0,   0,   255))  # azul
    rect(160, 160, 310, 310, rgb(255, 255, 0))    # amarillo
    time.sleep(3)

    print("Driver OK")
    fill(rgb(0, 0, 0))
    cleanup()
