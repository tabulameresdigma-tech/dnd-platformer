# Angel Dungeon — La Tumba de Tabula

Juego cooperativo top-down 2D (1–4 jugadores) en Python + Arcade 3, con 5 clases, combos elementales, calabozos procedurales extensos (12–18 salas con salones grandes y cámara tipo *Binding of Isaac*), salas de trampas intensas (incluyendo Tiras de Fuego Giratorias), **13 arquetipos de enemigos + 4 Mini-Ecos de Jefes**, **5 Mini-Bosses**, **11 Reliquias Activas y Pasivas**, **controles configurables**, **7 jefes cósmico-filosóficos únicos**, misión de lore con **Mnemosiel** y el **Laberinto del Olvido**, y **multijugador local + online Host–Cliente**.

---

## Los 7 Stages y Jefes Cósmico-Filosóficos

Cada stage cuenta con su presentación en pantalla, una puerta temática única y una **Placa de Lore** interactiva antes del combate:

1. **Stage 1 (*Umbral de la Tumba*) — Umbrael, el Eclipse de la Caverna** *(Eclipse · Alegoría de la Caverna)*
2. **Stage 2 (*Galería de las Cenizas*) — Cineris, la Nova del Devenir** *(Supernova · Panta Rhei de Heráclito)*
3. **Stage 3 (*Salón de los Eternos*) — Aión, el Púlsar del Retorno** *(Púlsar · El Eterno Retorno, 7 ciclos)*
4. **Stage 4 (*Cripta del Fuego Antiguo*) — Nomos, el Cuásar de Laplace** *(Cuásar · Determinismo vs. Libre Albedrío)*
5. **Stage 5 (*Cámara del Sello Prohibido*) — Nihil, el Horizonte de Sucesos** *(Agujero Negro · Nihilismo y el Absurdo)*
6. **Stage 6 (*Santuario de la Paradoja*) — Aporía, la Nebulosa de la Paradoja** *(Nebulosa Espejo · Aporía Socrática)*
7. **Stage 7 (*Abismo de Tabula*) — Tabula, la Singularidad Blanca** *(Singularidad · Tabula Rasa)* — incluye a **Mnemosiel, el Ángel de la Luz Fósil** y el stage oculto **Laberinto del Olvido** para desbloquear los Orbes de Memoria.

---

## Expansión *Profundidades del Calabozo*

- **Calabozos más largos y salones con cámara suave**: 12–18 salas por stage mezclando salas estándar (`20×11`) con salones largos y grandes (`32×11`, `20×18`, `28×16`), 2–4 salas de trampas (con muros aplastadores de doble púa, ballestas, tormentas de esferas rebotadoras y **Tiras de Fuego Giratorias estilo Mario Bros**), y **Cámaras del Tesoro Ocultas** detrás de trampas encadenadas.
- **Nuevos arquetipos, salas temáticas y Mini-Ecos de Jefes**:
  - Salas puras y combinadas con **Francotiradores** (mira láser), **Tanques de Espada Pesada** (cono amplio), **Toros de Embestida** (aturdimiento contra muros), **Arcanistas** (abanicos + teletransporte), **Kamikazes** (rápidos y explosivos en área) y **Slimes Divisores** (`1 → 2 → 4` rebotando cada vez más rápido).
  - **4 Mini-Ecos de Jefes** por afinidad de stage: *Diablillo de Espejismo*, *Piromante de Ceniza*, *Centinela Espejo* y *Acólito del Vacío*.
- **5 Mini-Bosses (Stages 1–5) y 11 Reliquias (5 Activas + 6 Pasivas)**:
  - **Centauro de la Estampida** (S1, sin cofre) → *Sombrero de la Estampida* (dash de embestida).
  - **Verdugo Solar** (S2) → *Anillo de Ceniza* · **Relojero del Púlsar** (S3) → *Botas de Mercurio* · **Tejedora de Sombras** (S4) → *Amuleto Vampírico* · **Solipsia, el Eco Solitario** (S5, caos prismático) → *Núcleo de Solipsia*.
  - Los **Jefes de cada Stage** sueltan **Reliquias Activas** (*Capa del Eclipse*, *Grimorio de la Nova*, *Reloj de Arena de Aión*, *Espejo de Aporía*), mientras los **Mini-Bosses** y las **Cámaras del Tesoro Ocultas** otorgan **Reliquias Pasivas** (*Corona de Órbita*, *Lente del Cuásar*, etc.).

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

## Controles *(editables en el menú **Controles** y desde Pausa)*

- **Jugador 1 / Cliente Online**:
  - `WASD`: mover
  - `Click Izquierdo`: ataque básico
  - `Click Derecho` o `Espacio`: habilidad especial *(configurable)*
  - `F`: usar **Reliquia Activa** *(configurable en Controles)*
  - `E`: recoger/equipar reliquia · abrir cofre · hablar/tienda · leer placa *(configurable)*
  - `Q`: beber poción directamente *(configurable)*
  - `M`: silenciar/activar audio · `ESC`: pausa / desconectar
- **Jugador 2 (solo local)**: `Flechas` mover · `J` atacar · `K` especial · `O` reliquia activa *(configurable)* · `Shift Der` / `L` interactuar / poción
- **Mandos**: `Stick Izq` mover · `Stick Der` / `A` atacar · `B` especial · `X` / `Y` interactuar / poción

---

## Desarrollo local desde código fuente

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
python main.py
```

### Modo Prueba para testear stages y jefes
```bash
# Saltar al Stage N (1..7) frente a la puerta del jefe sin morir:
python main.py --stage 4 --boss-door --test

# Opcional: elegir clase (fuego, oscuridad, naturaleza, rayo, caballero)
python main.py --stage 7 --boss-door --test --class caballero
```
En `--test`: no mueres (salva en 1 HP), **`H`** restaura vida al 100%, **`1`–`7`** cambia de stage, **`B`** teletransporta al Salón de Mini-Boss (Stages 1–5), **`R`** invoca la siguiente reliquia a tus pies y **`U`** desbloquea rápido los Orbes de Memoria en Stage 7.
