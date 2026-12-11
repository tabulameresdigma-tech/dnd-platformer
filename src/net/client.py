import json
import queue
import socket
import threading
from src.net.protocol import DEFAULT_PORT, encode_msg, parse_address


class GameClient:
    """Cliente TCP no bloqueante para unirse a una partida Host online."""

    def __init__(self):
        self.connected = False
        self.player_id: int | None = None
        self.error_message = ""
        self.remote_address = ""
        self._sock: socket.socket | None = None
        self._send_lock = threading.Lock()
        self.incoming: queue.Queue[dict] = queue.Queue()

    def connect(self, address_str: str, timeout: float = 5.0) -> tuple[bool, str]:
        host, port = parse_address(address_str, DEFAULT_PORT)
        self.remote_address = f"{host}:{port}"
        try:
            sock = socket.create_connection((host, port), timeout=timeout)
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            sock.settimeout(1.0)
            self._sock = sock
            self.connected = True
            self.error_message = ""
            threading.Thread(target=self._recv_loop, args=(sock,), daemon=True).start()
            return True, self.remote_address
        except OSError as exc:
            self.connected = False
            self.error_message = str(exc)
            return False, self.error_message

    def _recv_loop(self, sock: socket.socket):
        buf = b""
        try:
            while self.connected:
                try:
                    chunk = sock.recv(8192)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if not line:
                        continue
                    try:
                        msg = json.loads(line.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if isinstance(msg, dict):
                        if msg.get("type") == "welcome":
                            self.player_id = msg.get("player_id")
                        elif msg.get("type") == "error":
                            self.error_message = msg.get("message", "Error del servidor")
                        self.incoming.put(msg)
        finally:
            self.connected = False
            self.incoming.put({"type": "_disconnected"})

    def send(self, payload: dict) -> bool:
        if not self.connected or self._sock is None:
            return False
        data = encode_msg(payload)
        with self._send_lock:
            try:
                self._sock.sendall(data)
                return True
            except OSError:
                self.connected = False
                return False

    def poll(self) -> list[dict]:
        msgs = []
        while True:
            try:
                msgs.append(self.incoming.get_nowait())
            except queue.Empty:
                break
        return msgs

    def close(self):
        self.connected = False
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
