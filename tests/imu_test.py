"""Read the ICM-20948 and measure gyro bias.

SDA is GP16. SCL is GP17. VIN is Pico 3.3 V. GND is the ground rail.
The chip is held still for one second. The average gyro reading from
that second is the bias, and later readings have it removed.

Motors stay off. This does not use the magnetometer yet.
"""

from machine import I2C, Pin, PWM
import time

# Hold the driver off so a reset cannot leave a wheel spinning.
STBY = Pin(5, Pin.OUT)
for pin in (2, 3, 6, 7):
    Pin(pin, Pin.OUT).off()
for pin in (4, 8):
    pwm = PWM(Pin(pin))
    pwm.freq(20000)
    pwm.duty_u16(0)
STBY.off()

LED = Pin("LED", Pin.OUT)

# I2C0 hardware: GP16 is SDA, GP17 is SCL.
i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=400000)

# Bank 0 registers.
WHO_AM_I = 0x00
PWR_MGMT_1 = 0x06
PWR_MGMT_2 = 0x07
ACCEL_XOUT_H = 0x2D
BANK_SEL = 0x7F

# ±250 dps is 131 counts per degree per second.
# ±2 g is 16384 counts per g.
GYRO_LSB = 131
ACCEL_LSB = 16384

addr = None


def set_bank(bank):
    # Bits 5 and 4 pick the register bank. The other bits stay 0.
    i2c.writeto_mem(addr, BANK_SEL, bytes([bank << 4]))


def write_reg(bank, reg, value):
    set_bank(bank)
    i2c.writeto_mem(addr, reg, bytes([value]))


def read_bytes(bank, reg, count):
    set_bank(bank)
    return i2c.readfrom_mem(addr, reg, count)


def signed16(hi, lo):
    value = (hi << 8) | lo
    if value >= 32768:
        value -= 65536
    return value


def read_motion():
    # Twelve bytes: ax ay az gx gy gz, each high byte then low byte.
    raw = read_bytes(0, ACCEL_XOUT_H, 12)
    accel = []
    gyro = []
    for index in range(0, 6, 2):
        accel.append(signed16(raw[index], raw[index + 1]))
    for index in range(6, 12, 2):
        gyro.append(signed16(raw[index], raw[index + 1]))
    return accel, gyro


def find_chip():
    # Adafruit boards answer at 0x69 unless the address jumper is closed.
    for candidate in (0x69, 0x68):
        try:
            i2c.writeto(candidate, b"")
        except OSError:
            continue
        return candidate
    return None


def setup_chip():
    # Wake up and use the internal clock. 0x01 clears sleep.
    write_reg(0, PWR_MGMT_1, 0x01)
    time.sleep_ms(50)
    # Turn every accel and gyro axis on.
    write_reg(0, PWR_MGMT_2, 0x00)
    # Bank 2, GYRO_CONFIG_1: ±250 dps with the filter on.
    write_reg(2, 0x01, 0x21)
    # Bank 2, ACCEL_CONFIG: ±2 g with the filter on.
    write_reg(2, 0x14, 0x21)
    set_bank(0)


def calibrate(samples):
    # The board must not be moving. The average is the zero error.
    totals = [0, 0, 0]
    for _ in range(samples):
        _, gyro = read_motion()
        for axis in range(3):
            totals[axis] += gyro[axis]
        LED.toggle()
        time.sleep_ms(10)
    return [total // samples for total in totals]


def main():
    global addr
    print("imu scan", i2c.scan())
    addr = find_chip()
    if addr is None:
        print("imu not found")
        return
    set_bank(0)
    who = read_bytes(0, WHO_AM_I, 1)[0]
    print("imu address", hex(addr), "who", hex(who))
    if who != 0xEA:
        print("this is not an ICM-20948")
        return
    setup_chip()
    print("hold still")
    bias = calibrate(100)
    print(
        "gyro bias dps",
        bias[0] / GYRO_LSB,
        bias[1] / GYRO_LSB,
        bias[2] / GYRO_LSB,
    )
    next_print = time.ticks_ms()
    while True:
        accel, gyro = read_motion()
        now = time.ticks_ms()
        if time.ticks_diff(now, next_print) >= 200:
            next_print = now
            LED.toggle()
            print(
                "accel g",
                accel[0] / ACCEL_LSB,
                accel[1] / ACCEL_LSB,
                accel[2] / ACCEL_LSB,
            )
            print(
                "gyro dps",
                (gyro[0] - bias[0]) / GYRO_LSB,
                (gyro[1] - bias[1]) / GYRO_LSB,
                (gyro[2] - bias[2]) / GYRO_LSB,
            )


try:
    main()
finally:
    STBY.off()
    print("motors off, STBY low")
