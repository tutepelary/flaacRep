"""
Driver mínimo para pantalla TFT 3.5" ST7796S (320x480, SPI) en Raspberry Pi.

Pines (BCM), según esquemático:
    SCL -> GPIO11 (SCLK)   SDA -> GPIO10 (MOSI)   CS -> GPIO8 (CE0, lo maneja spidev)
    DC  -> GPIO4           RST -> GPIO16          BL  -> GPIO12
"""
import time
import spidev
import RPi.GPIO as GPIO

PIN_BL  = 12
PIN_DC  = 4
PIN_RST = 16

WIDTH  = 320
HEIGHT = 480

SPI_HZ    = 32_000_000   # si ves basura en pantalla, baja a 24_000_000 o 16_000_000
BRILLO    = 60           # retroiluminación 0-100

GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
for _pin in (PIN_BL, PIN_DC, PIN_RST):
    GPIO.setup(_pin, GPIO.OUT)
_pwm = GPIO.PWM(PIN_BL, 1000)
_pwm.start(BRILLO)

def set_brillo(pct):
    _pwm.ChangeDutyCycle(max(0, min(100, pct)))

spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = SPI_HZ
spi.mode = 0

def cleanup():
    _pwm.stop()
    GPIO.output(PIN_BL, GPIO.LOW)
    spi.close()
    GPIO.cleanup()

if __name__ == "__main__":
    time.sleep(3)

    print("Driver OK")
    cleanup()