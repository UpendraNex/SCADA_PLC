"""Probe port 10000 with RTU-over-TCP and ASCII-over-TCP Modbus framings."""
import socket
import time


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def try_sock(payload: bytes, label: str, wait: float = 1.5):
    s = socket.socket()
    s.settimeout(wait)
    try:
        s.connect(("127.0.0.1", 10000))
        s.sendall(payload)
        time.sleep(wait)
        try:
            resp = s.recv(512)
        except socket.timeout:
            resp = b""
        print(f"{label}: {len(resp)} bytes -> {resp[:60]!r}")
    except Exception as e:
        print(f"{label}: EXC {type(e).__name__}: {e}")
    finally:
        s.close()


# 1) Modbus RTU framing over TCP: read holding regs 0..3, unit 1
body = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x04])
crc = crc16(body)
rtu = body + bytes([crc & 0xFF, (crc >> 8) & 0xFF])
try_sock(rtu, "RTU-over-TCP unit1 FC3")

# 2) same, unit 0
body0 = bytes([0x00, 0x03, 0x00, 0x00, 0x00, 0x04])
crc0 = crc16(body0)
try_sock(body0 + bytes([crc0 & 0xFF, (crc0 >> 8) & 0xFF]), "RTU-over-TCP unit0 FC3")

# 3) Modbus ASCII framing over TCP
payload = ":010300000004\r\n"
try_sock(payload.encode(), "ASCII-over-TCP unit1 FC3")

# 4) bare RTU read coils 0..7 unit1
body = bytes([0x01, 0x01, 0x00, 0x00, 0x00, 0x08])
crc = crc16(body)
try_sock(body + bytes([crc & 0xFF, (crc >> 8) & 0xFF]), "RTU-over-TCP unit1 FC1")

print("probe3 done")
