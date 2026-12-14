"""Fábrica modular de encuentros de jefes por Stage (Fases 0 a 7)."""

from src.config import get_stage_boss_info
from src.entities.boss import BossEncounter, BossExitPortal
from src.entities.bosses.base import BaseBossEncounter
from src.entities.bosses.umbrael import UmbraelEncounter
from src.entities.bosses.cineris import CinerisEncounter
from src.entities.bosses.aion import AionEncounter
from src.entities.bosses.nomos import NomosEncounter
from src.entities.bosses.nihil import NihilEncounter
from src.entities.bosses.aporia import AporiaEncounter
from src.entities.bosses.tabula import TabulaEncounter

# Registro de los 7 jefes cósmico-filosóficos de La Tumba de Tabula.
BOSS_REGISTRY: dict[str, type[BaseBossEncounter]] = {
    "umbrael": UmbraelEncounter,
    "cineris": CinerisEncounter,
    "aion": AionEncounter,
    "nomos": NomosEncounter,
    "nihil": NihilEncounter,
    "aporia": AporiaEncounter,
    "tabula": TabulaEncounter,
}


def create_boss_encounter(stage: int = 1, num_players: int = 1, memory_orbs_unlocked: bool = False):
    """Instancia el jefe correspondiente al stage."""
    info = get_stage_boss_info(stage)
    boss_cls = BOSS_REGISTRY.get(info["boss_id"])
    if boss_cls is not None:
        if info["boss_id"] == "tabula":
            return boss_cls(stage=stage, num_players=num_players, memory_orbs_unlocked=memory_orbs_unlocked)
        return boss_cls(stage=stage, num_players=num_players)
    return BossEncounter(stage=stage, num_players=num_players)


__all__ = [
    "BaseBossEncounter",
    "BOSS_REGISTRY",
    "BossEncounter",
    "BossExitPortal",
    "create_boss_encounter",
]
