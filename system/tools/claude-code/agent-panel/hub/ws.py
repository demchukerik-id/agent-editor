"""Minimal WebSocket server side (RFC 6455) for the hub, standard library only.

Text frames only, no extensions. Client frames are masked, server frames are not.
"""
import base64
import hashlib
import struct

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME = 16 * 1024 * 1024  # screenshots travel as base64 text


def accept_key(key: str) -> str:
    return base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()


def handshake_response(key: str) -> bytes:
    return (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\nConnection: Upgrade\r\n"
        f"Sec-WebSocket-Accept: {accept_key(key)}\r\n\r\n"
    ).encode()


def encode(text: str, opcode: int = 1) -> bytes:
    data = text.encode() if isinstance(text, str) else text
    n = len(data)
    if n < 126:
        head = struct.pack("!BB", 0x80 | opcode, n)
    elif n < 65536:
        head = struct.pack("!BBH", 0x80 | opcode, 126, n)
    else:
        head = struct.pack("!BBQ", 0x80 | opcode, 127, n)
    return head + data


def _exact(rfile, n: int) -> bytes:
    buf = rfile.read(n)
    if buf is None or len(buf) < n:
        raise ConnectionError("socket closed")
    return buf


def read_message(rfile):
    """Return (opcode, payload bytes) of the next complete message; joins fragments."""
    parts, first_op = [], None
    while True:
        b1, b2 = _exact(rfile, 2)
        fin, op = b1 & 0x80, b1 & 0x0F
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack("!H", _exact(rfile, 2))[0]
        elif n == 127:
            n = struct.unpack("!Q", _exact(rfile, 8))[0]
        if n > MAX_FRAME:
            raise ConnectionError("frame too large")
        mask = _exact(rfile, 4) if b2 & 0x80 else None
        data = bytearray(_exact(rfile, n))
        if mask:
            for i in range(n):
                data[i] ^= mask[i % 4]
        if op >= 8:  # control frames are never fragmented
            return op, bytes(data)
        if first_op is None:
            first_op = op
        parts.append(bytes(data))
        if fin:
            return first_op, b"".join(parts)
