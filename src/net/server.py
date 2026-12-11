import json
import queue
import socket
import threading
from src.net.protocol import DEFAULT_PORT, encode_msg, get_local_ip


class GameServer:
    """Servidor TCP autoritativo para modo Host (soporta hasta 3 clientes remotos: P2, P3, P4)."""

    def __init__(self, host: str = "0.0.0.0", port: int = DEFAULT_PORT):
        self.host = host
        self.port = port
        self.local_ip = get_local_ip()
        self.running = False
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()
        self._clients: dict[int, socket.socket] = {}
        self.incoming: queue.Queue[tuple[int, dict]] = queue.Queue()

    def start(self) -> tuple[bool, str]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self.host, self.port))
            sock.listen(6)
            sock.settimeout(0.5)
            self._sock = sock
            self.running = True
            t = threading.Thread(target=self._accept_loop, daemon=True)
            t.start()
            return True, f"{self.local_ip}:{self.port}"
        except OSError as exc:
            return False, str(exc)

    def _next_free_player_id(self) -> int | None:
        for pid in (2, 3, 4):
            if pid not in self._clients:
                return pid
        return None

    def _accept_loop(self):
        while self.running and self._sock is not None:
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass

            with self._lock:
                pid = self._next_free_player_id()
                if pid is None:
                    try:
                        conn.sendall(encode_msg({"type": "error", "message": "Sala llena (máx. 4 jugadores)"}))
                        conn.close()
                    except OSError:
                        pass
                    continue
                self._clients[pid] = conn

            try:
                conn.sendall(encode_msg({"type": "welcome", "player_id": pid}))
            except OSError:
                self._drop_client(pid)
                continue

            self.incoming.put((pid, {"type": "_connected", "addr": f"{addr[0]}:{addr[1]}"}))
            threading.Thread(target=self._client_loop, args=(pid, conn), daemon=True).start()

    def _client_loop(self, pid: int, conn: socket.socket):
        buf = b""
        conn.settimeout(1.0)
        try:
            while self.running:
                try:
                    chunk = conn.recv(4096)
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
                        if isinstance(msg, dict):
                            self.incoming.put((pid, msg))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
        finally:
            self._drop_client(pid)

    def _drop_client(self, pid: int):
        removed = False
        with self._lock:
            conn = self._clients.pop(pid, None)
            if conn is not None:
                removed = True
                try:
                    conn.close()
                except OSError:
                    pass
        if removed:
            self.incoming.put((pid, {"type": "_disconnected"}))

    def connected_ids(self) -> list[int]:
        with self._lock:
            return sorted(self._clients.keys())

    def send_to(self, pid: int, payload: dict):
        data = encode_msg(payload)
        with self._lock:
            conn = self._clients.get(pid)
        if conn is None:
            return
        try:
            conn.sendall(data)
        except OSError:
            self._drop_client(pid)

    def broadcast(self, payload: dict):
        data = encode_msg(payload)
        with self._lock:
            items = list(self._clients.items())
        for pid, conn in items:
            try:
                conn.sendall(data)
            except OSError:
                self._drop_client(pid)

    def poll(self) -> list[tuple[int, dict]]:
        msgs = []
        while True:
            try:
                msgs.append(self.incoming.get_nowait())
            except queue.Empty:
                break
        return msgs

    def stop(self):
        self.running = False
        with self._lock:
            conns = list(self._clients.values())
            self._clients.clear()
        for c in conns:
            try:
                c.close()
            except OSError:
                pass
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
