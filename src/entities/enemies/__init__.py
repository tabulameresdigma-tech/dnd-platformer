from src.entities.enemy import Enemy
from src.entities.enemies.archetypes import (
    CUSTOM_ENEMY_TYPES as _BASE_CUSTOM_TYPES,
    SniperEnemy,
    JuggernautEnemy,
    ChargerEnemy,
    ArcanistEnemy,
    KamikazeEnemy,
    SlimeEnemy,
    get_custom_enemy_texture as _get_base_custom_texture,
    draw_enemy_telegraph_from_net as _draw_base_telegraph_from_net,
)
from src.entities.enemies.echoes import (
    ECHO_ENEMY_TYPES,
    MirageImpEnemy,
    AshPyromancerEnemy,
    VoidAcolyteEnemy,
    MirrorSentinelEnemy,
    get_echo_enemy_texture,
    draw_echo_telegraph_from_net,
)

MINIBOSS_TYPE_SET = {
    "centauro",
    "verdugo_solar",
    "relojero_pulsar",
    "tejedora_sombras",
    "solipsia",
}

CUSTOM_ENEMY_TYPES = _BASE_CUSTOM_TYPES | ECHO_ENEMY_TYPES | MINIBOSS_TYPE_SET


def get_custom_enemy_texture(enemy_type: str):
    if enemy_type in MINIBOSS_TYPE_SET:
        from src.entities.minibosses.catalog import get_miniboss_texture
        return get_miniboss_texture(enemy_type)
    if enemy_type in ECHO_ENEMY_TYPES:
        return get_echo_enemy_texture(enemy_type)
    return _get_base_custom_texture(enemy_type)


def draw_enemy_telegraph_from_net(e: dict):
    _draw_base_telegraph_from_net(e)
    draw_echo_telegraph_from_net(e)
    if e.get("t") in MINIBOSS_TYPE_SET:
        from src.entities.minibosses.catalog import draw_miniboss_telegraph_from_net
        draw_miniboss_telegraph_from_net(e)


def create_enemy(x: float, y: float, enemy_type: str = "melee", stage: int = 1, **kwargs) -> Enemy:
    """Factoría central de enemigos (clásicos + arquetipos Fase 10 + Mini-Ecos de Jefes Fase 11)."""
    if enemy_type == "sniper":
        return SniperEnemy(x, y, **kwargs)
    if enemy_type == "juggernaut":
        return JuggernautEnemy(x, y, **kwargs)
    if enemy_type == "charger":
        return ChargerEnemy(x, y, **kwargs)
    if enemy_type == "arcanist":
        return ArcanistEnemy(x, y, stage=stage, **kwargs)
    if enemy_type == "kamikaze":
        return KamikazeEnemy(x, y, **kwargs)
    if enemy_type == "slime":
        return SlimeEnemy(x, y, **kwargs)
    if enemy_type == "mirage_imp":
        return MirageImpEnemy(x, y, **kwargs)
    if enemy_type == "ash_pyromancer":
        return AshPyromancerEnemy(x, y, **kwargs)
    if enemy_type == "void_acolyte":
        return VoidAcolyteEnemy(x, y, **kwargs)
    if enemy_type == "mirror_sentinel":
        return MirrorSentinelEnemy(x, y, **kwargs)
    return Enemy(x, y, enemy_type=enemy_type, **kwargs)


__all__ = [
    "create_enemy",
    "CUSTOM_ENEMY_TYPES",
    "ECHO_ENEMY_TYPES",
    "SniperEnemy",
    "JuggernautEnemy",
    "ChargerEnemy",
    "ArcanistEnemy",
    "KamikazeEnemy",
    "SlimeEnemy",
    "MirageImpEnemy",
    "AshPyromancerEnemy",
    "VoidAcolyteEnemy",
    "MirrorSentinelEnemy",
    "get_custom_enemy_texture",
    "draw_enemy_telegraph_from_net",
]
