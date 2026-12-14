import arcade
from src.config import get_stage_boss_info, get_stage_scaling


class BaseBossEncounter:
    """Interfaz base para los 7 jefes cósmico-filosóficos de La Tumba de Tabula.

    Cada jefe futuro (Umbrael, Cineris, Aión, Nomos, Nihil, Aporía, Tabula)
    implementará esta interfaz para integrarse sin cambios invasivos en main.py.
    """

    def __init__(self, stage: int = 1, num_players: int = 1):
        self.stage = max(1, stage)
        self.num_players = max(1, num_players)
        self.boss_info = get_stage_boss_info(self.stage)
        self.scaling = get_stage_scaling(self.stage, self.num_players)
        self.boss = None
        self.boss_list = arcade.SpriteList()
        self.tentacle_list = arcade.SpriteList()
        self.banner_queue: list[tuple[str, tuple]] = []
        self.last_block_label: str = "¡INMUNE!"

    @property
    def is_defeated(self) -> bool:
        return self.boss is None or self.boss.hp <= 0

    @property
    def is_shielded(self) -> bool:
        return False

    def pop_banner(self) -> tuple[str, tuple] | None:
        if self.banner_queue:
            return self.banner_queue.pop(0)
        return None

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None) -> tuple[bool, int, bool]:
        raise NotImplementedError

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None):
        raise NotImplementedError

    def draw(self):
        raise NotImplementedError

    def to_net_dict(self) -> dict:
        raise NotImplementedError
