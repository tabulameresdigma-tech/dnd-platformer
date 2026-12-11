import math
import os
import arcade
from PIL import Image, ImageDraw
from src.paths import resource_path
from src.config import (
    CHEST_GOLD_NORMAL,
    CHEST_GOLD_EPIC,
    CHEST_INTERACT_RADIUS,
    SHOP_INTERACT_RADIUS,
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
)

_TEXTURE_CACHE: dict[str, arcade.Texture] = {}


def _load_or_build_chest_texture(rarity: str, state: str) -> arcade.Texture:
    key = f"chest_{rarity}_{state}"
    if key in _TEXTURE_CACHE:
        return _TEXTURE_CACHE[key]

    custom_path = resource_path(f"assets/sprites/items/{key}.png")
    if os.path.exists(custom_path):
        tex = arcade.load_texture(custom_path)
        _TEXTURE_CACHE[key] = tex
        return tex

    img = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if rarity == "epic":
        wood_main = (92, 34, 122, 255)
        wood_dark = (58, 20, 82, 255)
        trim = (245, 200, 66, 255)
        clasp = (230, 55, 95, 255)
    else:
        wood_main = (138, 86, 44, 255)
        wood_dark = (92, 54, 26, 255)
        trim = (196, 154, 72, 255)
        clasp = (248, 214, 88, 255)

    if state == "locked":
        wood_main = (72, 68, 80, 220)
        wood_dark = (48, 44, 56, 220)
        trim = (120, 120, 134, 230)
        clasp = (180, 70, 70, 240)

    # Sombra base
    d.ellipse((6, 36, 42, 45), fill=(0, 0, 0, 110))

    if state == "opened":
        # Tapa abierta hacia atrás
        d.rounded_rectangle((8, 7, 40, 20), radius=4, fill=wood_dark, outline=trim, width=2)
        # Interior con brillo de oro residual
        d.rectangle((10, 19, 38, 27), fill=(32, 24, 34, 255))
        d.ellipse((15, 21, 23, 27), fill=(245, 205, 65, 220))
        d.ellipse((24, 20, 33, 27), fill=(255, 225, 95, 220))
        # Cuerpo inferior
        d.rounded_rectangle((8, 24, 40, 40), radius=3, fill=wood_main, outline=trim, width=2)
        d.rectangle((21, 25, 27, 32), fill=clasp)
    else:
        # Cofre cerrado / bloqueado
        d.rounded_rectangle((8, 14, 40, 40), radius=5, fill=wood_main, outline=trim, width=2)
        # Tapa superior
        d.rounded_rectangle((8, 14, 40, 26), radius=5, fill=wood_dark, outline=trim, width=2)
        # Banda central metálica
        d.rectangle((9, 24, 39, 28), fill=trim)
        # Cerradura / joya central
        d.rounded_rectangle((20, 22, 28, 32), radius=2, fill=clasp, outline=(40, 26, 16, 255), width=1)
        if state == "locked":
            # Candado / cadena visual en X
            d.line((11, 16, 37, 38), fill=(190, 60, 60, 220), width=2)
            d.line((37, 16, 11, 38), fill=(190, 60, 60, 220), width=2)

    tex = arcade.Texture(name=key, image=img)
    _TEXTURE_CACHE[key] = tex
    return tex


def _load_or_build_shopkeeper_texture() -> arcade.Texture:
    key = "shopkeeper_npc"
    if key in _TEXTURE_CACHE:
        return _TEXTURE_CACHE[key]

    custom_path = resource_path("assets/sprites/items/shopkeeper.png")
    if os.path.exists(custom_path):
        tex = arcade.load_texture(custom_path)
        _TEXTURE_CACHE[key] = tex
        return tex

    img = Image.new("RGBA", (56, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Sombra
    d.ellipse((8, 42, 48, 53), fill=(0, 0, 0, 120))
    # Mostrador / altar de forja
    d.rounded_rectangle((6, 28, 50, 46), radius=4, fill=(108, 70, 40, 255), outline=(228, 184, 72, 255), width=2)
    # Monedas y poción sobre el mostrador
    d.ellipse((12, 31, 20, 39), fill=(250, 210, 60, 255))
    d.ellipse((35, 30, 44, 40), fill=(70, 210, 150, 255))
    # Capucha / mercader chibi detrás del mostrador
    d.ellipse((16, 8, 40, 30), fill=(48, 78, 124, 255), outline=(228, 184, 72, 255), width=2)
    # Cara y ojos brillantes
    d.ellipse((21, 16, 35, 27), fill=(30, 26, 40, 255))
    d.ellipse((23, 19, 26, 23), fill=(255, 224, 92, 255))
    d.ellipse((30, 19, 33, 23), fill=(255, 224, 92, 255))

    tex = arcade.Texture(name=key, image=img)
    _TEXTURE_CACHE[key] = tex
    return tex


class TreasureChest(arcade.Sprite):
    """Cofre de tesoro por sala que otorga oro a todo el equipo al abrirse."""

    def __init__(
        self,
        x: float,
        y: float,
        rarity: str = "normal",
        locked: bool = True,
        gold_reward: int | None = None,
    ):
        self.rarity = rarity
        self.gold_reward = gold_reward if gold_reward is not None else (
            CHEST_GOLD_EPIC if rarity == "epic" else CHEST_GOLD_NORMAL
        )
        self.state = "locked" if locked else "closed"

        super().__init__(_load_or_build_chest_texture(self.rarity, self.state))
        self.center_x = x
        self.center_y = y

        self.prompt_label = arcade.Text(
            "",
            x,
            y + 32,
            arcade.color.GOLD,
            10,
            anchor_x="center",
            bold=True,
        )

    @property
    def is_opened(self) -> bool:
        return self.state == "opened"

    def _refresh_texture(self):
        self.texture = _load_or_build_chest_texture(self.rarity, self.state)

    def unlock(self):
        if self.state == "locked":
            self.state = "closed"
            self._refresh_texture()

    def is_player_nearby(self, players: arcade.SpriteList, radius: float = CHEST_INTERACT_RADIUS) -> bool:
        for p in players:
            if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= radius:
                return True
        return False

    def open_chest(self, players: arcade.SpriteList) -> tuple[int, str]:
        if self.state != "closed":
            return 0, ""

        self.state = "opened"
        self._refresh_texture()

        for p in players:
            p.add_gold(self.gold_reward)

        label = "Cofre Épico" if self.rarity == "epic" else "Cofre de Tesoro"
        return self.gold_reward, f"¡{label}! +{self.gold_reward} oro para todo el equipo"

    def draw_prompt(self, players: arcade.SpriteList):
        if self.state == "opened":
            return
        if not self.is_player_nearby(players):
            return

        if self.state == "locked":
            self.prompt_label.text = "Limpia la sala para abrir"
            self.prompt_label.color = arcade.color.LIGHT_GRAY
        else:
            self.prompt_label.text = f"[E / X] Abrir (+{self.gold_reward} oro)"
            self.prompt_label.color = arcade.color.GOLD if self.rarity == "epic" else arcade.color.YELLOW

        self.prompt_label.x = self.center_x
        self.prompt_label.y = self.top + 8
        self.prompt_label.draw()


class ShopkeeperNPC(arcade.Sprite):
    """Mercader de la mazmorra en la sala segura para mejorar el equipo con oro."""

    def __init__(self, x: float, y: float):
        super().__init__(_load_or_build_shopkeeper_texture())
        self.center_x = x
        self.center_y = y

        self.name_label = arcade.Text(
            "MERCADER",
            x,
            y + 34,
            arcade.color.GOLD,
            10,
            anchor_x="center",
            bold=True,
        )
        self.prompt_label = arcade.Text(
            "[E / X] Tienda de Mejoras",
            x,
            y - 40,
            arcade.color.LIME_GREEN,
            10,
            anchor_x="center",
            bold=True,
        )

    def get_nearby_player(self, players: arcade.SpriteList):
        nearest = None
        best_dist = SHOP_INTERACT_RADIUS
        for p in players:
            if not p.is_alive:
                continue
            d = math.hypot(p.center_x - self.center_x, p.center_y - self.center_y)
            if d <= best_dist:
                best_dist = d
                nearest = p
        return nearest

    def draw_overlay(self, players: arcade.SpriteList):
        self.name_label.draw()
        if self.get_nearby_player(players) is not None:
            self.prompt_label.draw()


class RewardBanner:
    """Aviso temporal en pantalla para recompensas de cofres y compras."""

    def __init__(self):
        self.timer = 0.0
        self.label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 64,
            arcade.color.GOLD,
            14,
            anchor_x="center",
            bold=True,
        )

    def show(self, message: str, duration: float = 2.6, color=arcade.color.GOLD):
        self.label.text = message
        self.label.color = color
        self.timer = duration

    def update(self, delta_time: float):
        if self.timer > 0:
            self.timer = max(0.0, self.timer - delta_time)

    def draw(self):
        if self.timer <= 0:
            return
        box_w = 540
        box_h = 34
        left = SCREEN_WIDTH / 2 - box_w / 2
        bottom = SCREEN_HEIGHT - 74
        arcade.draw_lbwh_rectangle_filled(left, bottom, box_w, box_h, (18, 14, 28, 220))
        arcade.draw_lbwh_rectangle_outline(left, bottom, box_w, box_h, self.label.color, 2)
        self.label.draw()
