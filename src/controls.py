import json
import os
import arcade

# Acciones configurables y sus teclas por defecto
DEFAULT_KEYBINDS: dict[str, int] = {
    "relic_p1": arcade.key.F,
    "special_p1": arcade.key.SPACE,
    "interact_p1": arcade.key.E,
    "potion_p1": arcade.key.Q,
    "relic_p2": arcade.key.O,
}

ACTION_LABELS: list[tuple[str, str]] = [
    ("relic_p1", "Usar Reliquia Activa (P1)"),
    ("special_p1", "Habilidad Especial (P1)"),
    ("interact_p1", "Interactuar / Recoger (P1)"),
    ("potion_p1", "Usar Poción (P1)"),
    ("relic_p2", "Usar Reliquia Activa (P2)"),
]

_SPECIAL_KEY_NAMES: dict[int, str] = {
    arcade.key.SPACE: "ESPACIO",
    arcade.key.LSHIFT: "SHIFT IZQ",
    arcade.key.RSHIFT: "SHIFT DER",
    arcade.key.LCTRL: "CTRL IZQ",
    arcade.key.RCTRL: "CTRL DER",
    arcade.key.LALT: "ALT IZQ",
    arcade.key.RALT: "ALT DER",
    arcade.key.TAB: "TAB",
    arcade.key.ENTER: "ENTER",
    arcade.key.RETURN: "ENTER",
    arcade.key.BACKSPACE: "BACKSPACE",
    arcade.key.UP: "ARRIBA",
    arcade.key.DOWN: "ABAJO",
    arcade.key.LEFT: "IZQ",
    arcade.key.RIGHT: "DER",
}

# Teclas reservadas que no deben asignarse a acciones de juego
FORBIDDEN_BIND_KEYS = {
    arcade.key.ESCAPE,
    arcade.key.W,
    arcade.key.A,
    arcade.key.S,
    arcade.key.D,
    arcade.key.M,
}


def get_key_name(keycode: int) -> str:
    """Devuelve un nombre legible y corto para mostrar una tecla en el HUD y menú de controles."""
    if keycode in _SPECIAL_KEY_NAMES:
        return _SPECIAL_KEY_NAMES[keycode]
    if arcade.key.A <= keycode <= arcade.key.Z:
        return chr(keycode).upper()
    if arcade.key.KEY_0 <= keycode <= arcade.key.KEY_9:
        return chr(keycode)
    if arcade.key.F1 <= keycode <= arcade.key.F12:
        return f"F{keycode - arcade.key.F1 + 1}"
    # Fallback buscando en arcade.key
    for attr in dir(arcade.key):
        if attr.isupper() and getattr(arcade.key, attr, None) == keycode:
            return attr.replace("KEY_", "").replace("_", " ")
    return f"K{keycode}"


class ControlsConfig:
    """Gestor global de teclas configurables (con persistencia JSON en ~/.config/angel_dungeon/controls.json)."""

    def __init__(self):
        self.bindings: dict[str, int] = dict(DEFAULT_KEYBINDS)
        self._config_path = os.path.join(os.path.expanduser("~"), ".config", "angel_dungeon", "controls.json")
        self.load()

    def get(self, action: str) -> int:
        return int(self.bindings.get(action, DEFAULT_KEYBINDS.get(action, arcade.key.F)))

    def get_label(self, action: str) -> str:
        return get_key_name(self.get(action))

    def set(self, action: str, keycode: int) -> tuple[bool, str]:
        if action not in DEFAULT_KEYBINDS:
            return False, "Acción desconocida"
        if keycode in FORBIDDEN_BIND_KEYS:
            return False, f"La tecla [{get_key_name(keycode)}] está reservada para movimiento/sistema"
        # Si otra acción usaba esa tecla, intercambiarla automáticamente para evitar conflictos
        old_key = self.bindings[action]
        for other_act, other_key in list(self.bindings.items()):
            if other_act != action and other_key == keycode:
                self.bindings[other_act] = old_key
        self.bindings[action] = int(keycode)
        self.save()
        return True, f"Asignado a [{get_key_name(keycode)}]"

    def reset_defaults(self):
        self.bindings = dict(DEFAULT_KEYBINDS)
        self.save()

    def load(self):
        try:
            if os.path.exists(self._config_path):
                with open(self._config_path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, dict):
                    for act in DEFAULT_KEYBINDS:
                        if act in raw and isinstance(raw[act], int):
                            self.bindings[act] = raw[act]
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(self._config_path), exist_ok=True)
            with open(self._config_path, "w", encoding="utf-8") as fh:
                json.dump(self.bindings, fh, indent=2)
        except Exception:
            pass


controls = ControlsConfig()
