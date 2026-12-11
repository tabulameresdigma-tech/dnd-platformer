# Angel Dungeon — La Tumba de Tabula

Juego cooperativo top-down 2D (1–4 jugadores) en Python + Arcade 3, con 5 clases, combos elementales, niveles procedurales aleatorios, cofres de oro cooperativo, tienda de mejoras, pociones, jefe por niveles y **multijugador local + online Host–Cliente**.

---

## Descargar y jugar (Windows `.exe` / Linux)

1. Ve a la pestaña **Releases** de este repositorio en GitHub.
2. Descarga **`AngelDungeon-Windows.exe`** (en Windows) o **`AngelDungeon-Linux`** (en Linux).
3. En Windows, haz doble clic en `AngelDungeon-Windows.exe` *(si Windows SmartScreen avisa que es una app nueva, pulsa **Más información → Ejecutar de todas formas**)*.

---

## Cómo jugar Online con amigos (Host–Cliente)

No necesitas servidor de pago. Un jugador actúa como **Host** (puerto TCP `7777`) y hasta 3 amigos se unen como **Clientes**.

### Paso 1: Conectar sus PCs (elige una opción gratuita)
- **Opción A — Tailscale (recomendado, 2 minutos)**:
  1. Todos instalan [Tailscale](https://tailscale.com) y se unen a la misma red (o el Host comparte su máquina).
  2. El Host copia su IP de Tailscale (empieza por `100.x.x.x`).
- **Opción B — Playit.gg (sin que tus amigos instalen nada)**:
  1. Solo el Host abre [Playit.gg](https://playit.gg) y crea un túnel **TCP** apuntando a `127.0.0.1:7777`.
  2. Comparte la dirección que te da Playit (ej. `algo.gl.at.ply.gg:12345`).
- **Opción C — Red local (LAN)**:
  - Usa la IP local que muestra la pantalla del Lobby Host (`192.168.x.x:7777`).

### Paso 2: Entrar a la partida
1. **Host**: abre el juego → **Crear Partida Online (Host)** → elige tu personaje con `A`/`D` y espera a tus amigos.
2. **Amigos**: abren el juego → **Unirse a Partida Online (Cliente)** → escriben la dirección `IP:Puerto` → **Conectar** → eligen su personaje con `A`/`D`.
3. **Host**: pulsa **`ENTER`** para comenzar el descenso en la Tumba de Tabula.

---

## Controles

- **Jugador 1 / Cliente Online**:
  - `WASD`: mover
  - `Click Izquierdo`: ataque básico
  - `Click Derecho` o `Espacio`: habilidad especial
  - `E`: abrir cofre / abrir tienda (cerca del Mercader) / beber poción
  - `Q`: beber poción directamente
  - `M`: silenciar/activar audio · `ESC`: pausa / desconectar
- **Jugador 2 (solo local)**: `Flechas` mover · `J` atacar · `K` especial · `Shift Der` / `L` interactuar / poción
- **Mandos**: `Stick Izq` mover · `Stick Der` / `A` atacar · `B` especial · `X` / `Y` interactuar / poción

---

## Desarrollo local desde código fuente

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
python main.py
```
