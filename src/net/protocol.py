import json
import socket

DEFAULT_PORT = 7777


def encode_msg(payload: dict) -> bytes:
    return (json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def send_msg(sock: socket.socket, payload: dict) -> bool:
    try:
        sock.sendall(encode_msg(payload))
        return True
    except OSError:
        return False


def parse_address(raw: str, default_port: int = DEFAULT_PORT) -> tuple[str, int]:
    """Acepta '192.168.1.5', '100.80.1.2:7777' o 'ejemplo.playit.gg:12345'."""
    text = raw.strip()
    if not text:
        return "127.0.0.1", default_port
    if ":" in text:
        host_part, port_part = text.rsplit(":", 1)
        try:
            return host_part.strip() or "127.0.0.1", int(port_part.strip())
        except ValueError:
            return host_part.strip() or "127.0.0.1", default_port
    return text, default_port


def get_local_ip() -> str:
    """Obtiene la IP local principal para mostrarla al Host."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"
