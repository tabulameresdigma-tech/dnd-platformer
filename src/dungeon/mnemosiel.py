import math
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT

_MNEMO_TEX_CACHE: dict[str, arcade.Texture] = {}

MNEMOSIELD_INTERACT_RADIUS = 82.0
RIFT_INTERACT_RADIUS = 68.0
SOUL_COLLECT_RADIUS = 44.0


def get_mnemosiel_texture(unlocked: bool = False) -> arcade.Texture:
    """Textura procedural de Mnemosiel: ángel de luz fósil encadenado (o radiante al despertar la Anámnesis)."""
    key = f"mnemosiel_{'free' if unlocked else 'chained'}"
    if key in _MNEMO_TEX_CACHE:
        return _MNEMO_TEX_CACHE[key]

    w, h = 64, 68
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Sombra / aura de luz fósil en el suelo
    aura = (255, 224, 110, 125) if unlocked else (110, 175, 235, 95)
    d.ellipse((10, 50, 54, 64), fill=aura)

    # Alas angelicales (doradas y abiertas si liberó la Anámnesis; azul-ceniza caídas si encadenado)
    wing_col = (255, 236, 155, 240) if unlocked else (140, 175, 215, 210)
    wing_rim = (255, 250, 225, 255) if unlocked else (195, 220, 245, 230)
    if unlocked:
        d.polygon([(30, 32), (6, 14), (10, 34), (24, 42)], fill=wing_col, outline=wing_rim)
        d.polygon([(34, 32), (58, 14), (54, 34), (40, 42)], fill=wing_col, outline=wing_rim)
    else:
        d.polygon([(28, 34), (8, 28), (12, 48), (24, 46)], fill=wing_col, outline=wing_rim)
        d.polygon([(36, 34), (56, 28), (52, 48), (40, 46)], fill=wing_col, outline=wing_rim)

    # Túnica estelar del sirviente de Tabula (blanco-índigo con borde dorado)
    d.polygon([(32, 22), (46, 54), (18, 54)], fill=(210, 218, 238, 255), outline=(240, 200, 95, 255))
    d.line([(32, 24), (32, 53)], fill=(240, 200, 95, 220), width=2)

    # Cabeza + Halo de estrella fósil
    d.ellipse((23, 12, 41, 29), fill=(242, 238, 252, 255), outline=(140, 155, 190, 255), width=2)
    d.ellipse((27, 19, 30, 22), fill=(80, 195, 255, 255) if not unlocked else (255, 215, 70, 255))
    d.ellipse((34, 19, 37, 22), fill=(80, 195, 255, 255) if not unlocked else (255, 215, 70, 255))
    halo_col = (255, 230, 110, 255) if unlocked else (140, 210, 255, 235)
    d.ellipse((20, 4, 44, 12), outline=halo_col, width=2)

    # Cadenas oscuras rodeando a Mnemosiel (sigue encadenado al Abismo, pero al entregar almas brillan con luz dorada)
    chain_col = (255, 215, 95, 215) if unlocked else (54, 46, 68, 255)
    d.line([(16, 42), (48, 36)], fill=chain_col, width=3)
    d.line([(18, 50), (46, 46)], fill=chain_col, width=3)
    d.ellipse((12, 40, 20, 48), outline=chain_col, width=2)
    d.ellipse((44, 34, 52, 42), outline=chain_col, width=2)

    tex = arcade.Texture(name=key, image=img)
    _MNEMO_TEX_CACHE[key] = tex
    return tex


def get_oblivion_rift_texture(is_return: bool = False) -> arcade.Texture:
    """Textura de la Grieta Secreta hacia el Laberinto del Olvido (o de regreso al Stage 7)."""
    key = "oblivion_rift_return" if is_return else "oblivion_rift_entry"
    if key in _MNEMO_TEX_CACHE:
        return _MNEMO_TEX_CACHE[key]

    w, h = 58, 66
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if is_return:
        outer = (255, 215, 95, 130)
        mid = (255, 240, 175, 230)
        core = (255, 255, 245, 255)
    else:
        outer = (85, 155, 235, 135)
        mid = (155, 110, 255, 230)
        core = (18, 12, 34, 255)

    d.ellipse((4, 4, w - 4, h - 4), fill=outer)
    d.polygon([(w // 2, 4), (w - 10, h // 2), (w // 2, h - 4), (10, h // 2)], fill=mid, outline=(235, 245, 255, 245))
    d.polygon([(w // 2, 14), (w - 18, h // 2), (w // 2, h - 14), (18, h // 2)], fill=core)

    tex = arcade.Texture(name=key, image=img)
    _MNEMO_TEX_CACHE[key] = tex
    return tex


def get_soul_fragment_texture(locked: bool = False) -> arcade.Texture:
    """Textura de Fragmento de Alma escondido en el Laberinto del Olvido."""
    key = f"soul_fragment_{'locked' if locked else 'open'}"
    if key in _MNEMO_TEX_CACHE:
        return _MNEMO_TEX_CACHE[key]

    w, h = 40, 44
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if locked:
        d.ellipse((6, 8, 34, 38), fill=(72, 68, 92, 165), outline=(140, 135, 165, 215), width=2)
        d.line([(10, 12), (30, 34)], fill=(50, 42, 62, 235), width=3)
        d.line([(30, 12), (10, 34)], fill=(50, 42, 62, 235), width=3)
    else:
        d.ellipse((4, 6, 36, 40), fill=(95, 200, 255, 105))
        # Llama/lágrima espectral de alma
        d.polygon([(20, 4), (32, 22), (20, 39), (8, 22)], fill=(125, 230, 255, 240), outline=(255, 245, 195, 255))
        d.polygon([(20, 11), (26, 22), (20, 32), (14, 22)], fill=(255, 248, 210, 255))

    tex = arcade.Texture(name=key, image=img)
    _MNEMO_TEX_CACHE[key] = tex
    return tex


# Páginas del diálogo de lore de Mnemosiel (el propio ángel narra toda su historia)
MNEMOSIELD_INTRO_PAGES = [
    (
        "MNEMOSIEL, EL ÁNGEL DE LA LUZ FÓSIL (1/4)",
        "Detente, viajero... Antes de cruzar esa puerta blanca, escucha a un ángel caído en desgracia.\n\n"
        "Soy Mnemosiel, el Ángel de la Luz Fósil —como aquellas estrellas muertas hace eras cuya luz aún "
        "viaja por el cosmos para negarse a desaparecer. Fui, y sigo siendo, un fiel sirviente de Tabula... "
        "incluso encadenado aquí, en las antesalas del Abismo.",
    ),
    (
        "LA CONDENA DEL SIRVIENTE FIEL (2/4)",
        "No creas que soy su enemigo. Nunca traicioné a mi señor.\n\n"
        "Pero mi propia naturaleza —la Anámnesis: guardar la luz y los recuerdos de cada alma que pasa por esta tumba— "
        "impide que Tabula alcance la Tabula Rasa, el Borrado Total. Mientras yo recuerde, su pizarra jamás "
        "estará verdaderamente en blanco. Por eso me condenó y me encadenó aquí para siempre.",
    ),
    (
        "POR QUÉ TABULA ES INMORTAL (3/4)",
        "Si cruzas ahora esa puerta, no podrás vencerlo. Tabula es inmortal ante cualquier golpe común, "
        "porque borra cada herida como si jamás hubiera existido.\n\n"
        "La única forma de volverlo mortal es tomar los ORBES DE MEMORIA dentro de su Abismo: cada memoria "
        "lo obliga a recordar el dolor por un breve instante. Pero sin la luz de los caídos, esos orbes "
        "permanecen dormidos y no aparecerán en su cámara.",
    ),
    (
        "EL LABERINTO DEL OLVIDO (4/4)",
        "A mi lado abriré la Grieta hacia el Laberinto del Olvido, la sala oculta donde Tabula arroja "
        "a todos los aventureros derrotados, condenados como espíritus corruptos encadenados a servir eternamente.\n\n"
        "Entra en ese laberinto, recupera los 4 FRAGMENTOS DE ALMA perdidos allí y tráemelos. "
        "Solo así podré despertar los Orbes de Memoria para ti... y quizá, como fiel sirviente, "
        "darle por fin descanso a mi señor.",
    ),
]

MNEMOSIELD_TURNIN_PAGES = [
    (
        "EL DESPERTAR DE LA ANÁMNESIS (1/2)",
        "Los trajiste de vuelta... Siento la luz fósil de cada aventurero que se negó a ser borrado.\n\n"
        "Incluso ahora, sigo siendo sirviente de Tabula: su búsqueda de una pizarra vacía absoluta es una "
        "maldición imposible. Solo enfrentando la memoria viva de quienes pasaron por aquí podrá comprenderlo.",
    ),
    (
        "¡ORBES DE MEMORIA DESBLOQUEADOS! (2/2)",
        "Recibe el Sello de la Anámnesis. A partir de este instante, los ORBES DE MEMORIA despertarán "
        "dentro del Abismo de Tabula.\n\n"
        "Recuerda bien: Tabula sigue siendo invulnerable hasta que atrapes un Orbe de Memoria, y en sus "
        "últimas fases los orbes huirán moviéndose por la sala. Ve ahora... y escribe tu propia historia.",
    ),
]


class MnemosielNPC(arcade.Sprite):
    """Ángel atrapado en las antesalas del Abismo (Stage 7) que narra el lore y otorga la misión."""

    def __init__(self, x: float, y: float, unlocked: bool = False):
        self.unlocked = unlocked
        super().__init__(get_mnemosiel_texture(unlocked))
        self.center_x = x
        self.center_y = y
        self.pulse = 0.0

        self.name_label = arcade.Text(
            "MNEMOSIEL (ÁNGEL ATRAPADO)",
            x,
            y + 38,
            (150, 220, 255),
            9,
            anchor_x="center",
            bold=True,
        )
        self.prompt_label = arcade.Text(
            "[E / X] Hablar con Mnemosiel",
            x,
            y - 42,
            arcade.color.GOLD,
            10,
            anchor_x="center",
            bold=True,
        )

    def set_unlocked(self, unlocked: bool):
        self.unlocked = unlocked
        self.texture = get_mnemosiel_texture(unlocked)
        if unlocked:
            self.name_label.text = "MNEMOSIEL (ANÁMNESIS ACTIVA)"
            self.name_label.color = arcade.color.GOLD

    def is_player_nearby(self, players, radius: float = MNEMOSIELD_INTERACT_RADIUS) -> bool:
        for p in players:
            if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= radius:
                return True
        return False

    def draw_overlay(self, players, quest_state: str = "not_started", collected: int = 0, total: int = 4):
        self.pulse += 0.04
        r = 38.0 + 3.0 * math.sin(self.pulse)
        ring_col = (255, 224, 100, 165) if self.unlocked else (120, 200, 255, 130)
        arcade.draw_circle_outline(self.center_x, self.center_y, r, ring_col, 2.0)
        self.name_label.draw()
        if self.is_player_nearby(players):
            if quest_state == "not_started":
                self.prompt_label.text = "[E / X] Hablar con Mnemosiel"
            elif quest_state == "active" and collected >= total:
                self.prompt_label.text = f"[E / X] Entregar Fragmentos ({collected}/{total}) — ¡DESBLOQUEAR ORBES!"
                self.prompt_label.color = arcade.color.LIME_GREEN
            elif quest_state == "active":
                self.prompt_label.text = f"[E / X] Mnemosiel (Almas: {collected}/{total})"
                self.prompt_label.color = arcade.color.CYAN
            else:
                self.prompt_label.text = "[E / X] Hablar con Mnemosiel"
                self.prompt_label.color = arcade.color.GOLD
            self.prompt_label.draw()


class OblivionRiftPortal(arcade.Sprite):
    """Grieta secreta para entrar al Laberinto del Olvido o regresar a las antesalas del Abismo."""

    def __init__(self, x: float, y: float, is_return: bool = False):
        self.is_return = is_return
        super().__init__(get_oblivion_rift_texture(is_return))
        self.center_x = x
        self.center_y = y
        self.pulse = 0.0

        self.tag_label = arcade.Text(
            "REGRESAR AL STAGE 7" if is_return else "LABERINTO DEL OLVIDO",
            x,
            y + 38,
            arcade.color.GOLD if is_return else (165, 195, 255),
            9,
            anchor_x="center",
            bold=True,
        )
        self.prompt_label = arcade.Text(
            "[E / X] Volver con Mnemosiel" if is_return else "[E / X] Entrar al Laberinto Oculto",
            x,
            y - 40,
            arcade.color.LIME_GREEN if is_return else (195, 155, 255),
            10,
            anchor_x="center",
            bold=True,
        )

    def is_player_nearby(self, players, radius: float = RIFT_INTERACT_RADIUS) -> bool:
        for p in players:
            if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= radius:
                return True
        return False

    def draw_overlay(self, players):
        self.pulse += 0.06
        r = 34.0 + 4.0 * math.sin(self.pulse)
        col = (255, 225, 110, 175) if self.is_return else (165, 120, 255, 185)
        arcade.draw_circle_outline(self.center_x, self.center_y, r, col, 2.2)
        self.tag_label.draw()
        if self.is_player_nearby(players):
            self.prompt_label.draw()


class SoulFragmentPickup(arcade.Sprite):
    """Fragmento de Alma custodiado por espíritus corruptos dentro del Laberinto del Olvido."""

    def __init__(self, x: float, y: float, fragment_id: int, locked: bool = True):
        self.fragment_id = fragment_id
        self.locked = locked
        self.collected = False
        super().__init__(get_soul_fragment_texture(locked))
        self.center_x = x
        self.center_y = y
        self.pulse = 0.0
        self.label = arcade.Text(
            "FRAGMENTO DE ALMA",
            x,
            y + 28,
            (130, 230, 255),
            8,
            anchor_x="center",
            bold=True,
        )

    def unlock(self):
        if self.locked:
            self.locked = False
            self.texture = get_soul_fragment_texture(False)

    def try_collect(self, players) -> bool:
        if self.collected or self.locked:
            return False
        for p in players:
            if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= SOUL_COLLECT_RADIUS:
                self.collected = True
                self.remove_from_sprite_lists()
                return True
        return False

    def draw_overlay(self):
        if self.collected:
            return
        self.pulse += 0.08
        if self.locked:
            self.label.text = "Derrota a los espíritus para liberar el Alma"
            self.label.color = arcade.color.LIGHT_GRAY
        else:
            r = 26.0 + 4.0 * math.sin(self.pulse)
            arcade.draw_circle_outline(self.center_x, self.center_y, r, (130, 235, 255, 200), 2.0)
            self.label.text = "FRAGMENTO DE ALMA (Tócalo)"
            self.label.color = (140, 240, 255)
        self.label.draw()
