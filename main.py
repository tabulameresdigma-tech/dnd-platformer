import math
import os
import random
import sys

# En ejecutables --onefile sin consola en Windows, stdout/stderr pueden ser None.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import arcade
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_TITLE,
    COLOR_FLOOR,
    SPELL_SPEED,
    TILE_SIZE,
    HEAL_RADIUS,
    CONTROLLER_DEADZONE,
    SHOP_UPGRADES,
)
from src.dungeon import room
from src.dungeon.dungeon import Dungeon
from src.dungeon.traps import CrushingWall, ArrowTrap, BouncingFireball
from src.entities.player import AngelPlayer
from src.entities.spell import Spell, MeleeSlash, LightningBeam
from src.entities.enemy import Enemy, EnemyProjectile
from src.entities.companion import NatureCompanion
from src.entities.boss import BossEncounter, BossExitPortal
from src.entities.treasure import RewardBanner
from src.graphics.vfx import VFXManager
from src.graphics.hud import GameHUD, StageWelcomeOverlay
from src.audio import audio
from src.views.menu_view import MainMenuView
from src.views.lobby_view import LobbyView
from src.views.end_view import EndGameView
from src.views.shop_view import ShopView
from src.views.pause_view import PauseView
from src.views.stage_summary_view import StageSummaryView


class GameView(arcade.View):
    def __init__(self, team_config: list, controllers: list, server=None):
        super().__init__()
        self.team_config = team_config
        self.controllers = controllers
        self.server = server
        self._net_inputs: dict[int, dict] = {}
        self._net_events: list[dict] = []
        self._net_broadcast_timer = 0.0

        self.dungeon = None
        self.player_list = None
        self.companion_list = None
        self.player_physics = []
        self.spell_list = None
        self.beam_list: list[LightningBeam] = []
        self.enemy_list = None
        self.enemy_physics = []
        self.enemy_projectile_list = None  # Nueva lista para proyectiles de artilleros

        # Listas de trampas y Jefe
        self.crusher_list = None
        self.arrow_trap_list = None
        self.trap_projectile_list = None
        self.fireball_list = None
        self.boss_encounter = None
        self.boss_portal = None
        self.boss_portal_list = None

        self.stage = 1
        self.keys_pressed = set()
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.vfx = VFXManager()
        self.hud = None
        self.room_fade_alpha = 0.0
        self.world_camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR
        self.keys_pressed.clear()
        if self.dungeon:
            track = "bgm_boss" if self.dungeon.current_room.is_boss_room else "bgm_dungeon"
            audio.play_music(track)

    def setup(self):
        self.stage = 1
        self.player_list = arcade.SpriteList()
        self.companion_list = arcade.SpriteList()
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.vfx.clear()

        for idx, cfg in enumerate(self.team_config):
            px = SCREEN_WIDTH / 2 + (idx - 1) * 40
            py = SCREEN_HEIGHT / 2
            player = AngelPlayer(player_id=cfg["id"], element=cfg["element"], x=px, y=py)
            player.input_type = cfg["input_type"]
            player.controller = cfg["controller"]
            self.player_list.append(player)

            if player.element == "naturaleza":
                self.companion_list.append(NatureCompanion(owner=player))

        self.dungeon = Dungeon(stage=self.stage, num_players=len(self.player_list))
        self.hud = GameHUD(self.player_list)
        self._load_current_room()
        self.stage_welcome.show(self.stage)
        self._emit_net({"t": "welcome", "stage": self.stage})
        self._broadcast_snapshot()

    def advance_to_next_stage(self):
        """Avanza al siguiente nivel aleatorio conservando el equipo, oro y mejoras."""
        self.stage += 1
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.boss_portal = None
        self.boss_portal_list = arcade.SpriteList()
        self.reward_banner = RewardBanner()
        self.vfx.clear()

        for idx, player in enumerate(self.player_list):
            player.reset_stage_potion_limit()
            if not player.is_alive:
                player.hp = max(1, int(player.max_hp * 0.35))
                player.alpha = 255
            else:
                player.heal(max(15, int(player.max_hp * 0.35)))
            player.center_x = SCREEN_WIDTH / 2 + (idx - 1) * 40
            player.center_y = SCREEN_HEIGHT / 2
            player.invuln_timer = 0.8

        self.dungeon = Dungeon(stage=self.stage, num_players=len(self.player_list))
        self._load_current_room()
        self.stage_welcome.show(self.stage)
        self._emit_net({"t": "welcome", "stage": self.stage})
        self._broadcast_snapshot()

    def _emit_net(self, event: dict):
        if self.server is not None:
            self._net_events.append(event)

    def _poll_network(self):
        if self.server is None:
            return
        for pid, msg in self.server.poll():
            mtype = msg.get("type")
            if mtype == "input":
                prev = self._net_inputs.get(pid, {})
                self._net_inputs[pid] = {
                    "dx": float(msg.get("dx", 0.0)),
                    "dy": float(msg.get("dy", 0.0)),
                    "ax": float(msg.get("ax", SCREEN_WIDTH / 2)),
                    "ay": float(msg.get("ay", SCREEN_HEIGHT / 2)),
                    "sh": bool(prev.get("sh") or msg.get("sh")),
                    "sp": bool(prev.get("sp") or msg.get("sp")),
                    "it": bool(prev.get("it") or msg.get("it")),
                    "pt": bool(prev.get("pt") or msg.get("pt")),
                }
            elif mtype == "shop_buy":
                up_id = msg.get("upgrade_id")
                up_cfg = next((u for u in SHOP_UPGRADES if u["id"] == up_id), None)
                player = next((p for p in self.player_list if p.player_id == pid), None)
                if player and up_cfg:
                    ok, fb = player.buy_upgrade(up_cfg, all_players=self.player_list)
                    if ok:
                        audio.play_sfx("shop_buy")
                    self.server.send_to(pid, {"type": "shop_feedback", "ok": ok, "msg": fb})
                    self._broadcast_snapshot()

    def _broadcast_snapshot(self, view_mode: str = "game", meta: dict | None = None):
        if self.server is None or self.dungeon is None:
            return
        room = self.dungeon.current_room

        boss_data = None
        if self.boss_encounter:
            be = self.boss_encounter
            boss_data = {
                "x": round(be.boss.center_x, 1),
                "y": round(be.boss.center_y, 1),
                "hp": be.boss.hp,
                "mhp": be.boss.max_hp,
                "sh": be.is_shielded,
                "vt": round(be.vulnerable_timer, 1),
                "rwarn": round(be.ray_timer, 1) if 0 < be.ray_timer <= be.ray_warning_time else 0.0,
                "rflash": round(be.ray_flash_timer, 2),
                "bolts": [[(round(px, 1), round(py, 1)) for px, py in b] for b in be.ray_bolts] if be.ray_flash_timer > 0 else [],
                "zones": [
                    {"x": round(z.center_x, 1), "y": round(z.center_y, 1), "d": z.durability, "md": z.max_durability}
                    for z in be.safe_zones
                ],
                "tents": [
                    {"x": round(t.center_x, 1), "y": round(t.center_y, 1), "hp": t.hp, "mhp": t.max_hp, "cc": t.can_cast}
                    for t in be.tentacle_list
                ],
                "tspells": [
                    {"x": round(ts.center_x, 1), "y": round(ts.center_y, 1), "a": round(ts.angle, 1)}
                    for ts in be.tentacle_spell_list
                ],
                "exps": [
                    {"x": round(ex.x, 1), "y": round(ex.y, 1), "r": ex.radius, "wt": round(ex.warning_timer, 2), "ex": ex.exploded}
                    for ex in be.explosions
                ],
            }

        portal_data = None
        if self.boss_portal:
            ins, tot = self.boss_portal.count_players_inside(self.player_list)
            portal_data = {
                "x": round(self.boss_portal.center_x, 1),
                "y": round(self.boss_portal.center_y, 1),
                "ns": self.boss_portal.next_stage,
                "in": ins,
                "tot": tot,
            }

        payload = {
            "type": "snapshot",
            "view": view_mode,
            "meta": meta or {},
            "stage": self.stage,
            "rc": list(room.coords),
            "rm": {
                "doors": sorted(list(room.doors)),
                "pillars": [list(p) for p in room.pillars],
                "cl": room.cleared,
                "boss": room.is_boss_room,
            },
            "map": [
                {
                    "c": list(c),
                    "v": r.visited,
                    "cl": r.cleared,
                    "b": r.is_boss_room,
                    "t": bool(r.trap_configs),
                    "s": r.shopkeeper is not None,
                    "ch": (r.chest.state if r.chest else None),
                }
                for c, r in self.dungeon.rooms.items()
            ],
            "chest": (
                {"x": round(room.chest.center_x, 1), "y": round(room.chest.center_y, 1), "r": room.chest.rarity, "st": room.chest.state}
                if room.chest else None
            ),
            "shop": (
                [round(room.shopkeeper.center_x, 1), round(room.shopkeeper.center_y, 1)]
                if room.shopkeeper else None
            ),
            "players": [
                {
                    "id": p.player_id,
                    "el": p.element,
                    "x": round(p.center_x, 1),
                    "y": round(p.center_y, 1),
                    "hp": p.hp,
                    "mhp": p.max_hp,
                    "g": p.gold,
                    "pot": p.potions,
                    "pb": p.potions_bought_this_stage,
                    "st": round(p.special_timer, 2),
                    "scd": round(p.special_cooldown_duration, 2),
                    "fr": p.facing_right,
                    "sh": p.is_shield_blocking,
                    "col": list(p.spell_color[:3]),
                    "dmg": p.damage,
                    "spd": p.move_speed,
                    "ulvl": dict(p.upgrade_levels),
                }
                for p in self.player_list
            ],
            "comps": [
                {"x": round(c.center_x, 1), "y": round(c.center_y, 1), "fr": c.facing_right}
                for c in self.companion_list
            ],
            "enemies": [
                {"t": e.enemy_type, "x": round(e.center_x, 1), "y": round(e.center_y, 1), "hp": e.hp, "mhp": e.max_hp, "fr": e.facing_right}
                for e in self.enemy_list
            ],
            "eprojs": [
                {"x": round(ep.center_x, 1), "y": round(ep.center_y, 1), "sz": ep.orb_size, "a": round(ep.angle, 1)}
                for ep in self.enemy_projectile_list
            ],
            "spells": [
                {
                    "x": round(sp.center_x, 1),
                    "y": round(sp.center_y, 1),
                    "c": list(sp.spell_color[:3]),
                    "m": sp.is_melee,
                    "a": round(sp.angle, 1),
                    "sz": 14,
                }
                for sp in self.spell_list
            ],
            "beams": [
                {"x1": round(b.start_x, 1), "y1": round(b.start_y, 1), "x2": round(b.end_x, 1), "y2": round(b.end_y, 1)}
                for b in self.beam_list
            ],
            "crushers": [
                {"x": round(c.center_x, 1), "y": round(c.center_y, 1), "w": c.width}
                for c in self.crusher_list
            ],
            "aboxes": [
                {"x": round(a.center_x, 1), "y": round(a.center_y, 1)}
                for a in self.arrow_trap_list
            ],
            "arrows": [
                {"x": round(a.center_x, 1), "y": round(a.center_y, 1), "a": round(a.angle, 1)}
                for a in self.trap_projectile_list
            ],
            "fballs": [
                {"x": round(f.center_x, 1), "y": round(f.center_y, 1), "sz": f.width, "a": round(f.angle, 1)}
                for f in self.fireball_list
            ],
            "boss": boss_data,
            "portal": portal_data,
            "ev": self._net_events,
        }
        self._net_events = []
        self.server.broadcast(payload)

    def _load_current_room(self, entered_from: str = None):
        room = self.dungeon.current_room
        room.visited = True
        self.room_fade_alpha = 210.0 if entered_from else 120.0
        self.spell_list = arcade.SpriteList()
        self.beam_list = []
        self.enemy_list = arcade.SpriteList()
        self.enemy_physics = []
        self.enemy_projectile_list = arcade.SpriteList()
        self.player_physics = []

        self.crusher_list = arcade.SpriteList()
        self.arrow_trap_list = arcade.SpriteList()
        self.trap_projectile_list = arcade.SpriteList()
        self.fireball_list = arcade.SpriteList()
        self.boss_portal_list = arcade.SpriteList()
        self.boss_portal = None
        self.vfx.clear()

        scaling = self.dungeon.scaling
        if room.is_boss_room:
            if not room.cleared:
                self.boss_encounter = BossEncounter(stage=self.stage, num_players=len(self.player_list))
            else:
                self.boss_encounter = None
                self.boss_portal = BossExitPortal(next_stage=self.stage + 1)
                self.boss_portal_list.append(self.boss_portal)
        else:
            self.boss_encounter = None
        audio.play_music("bgm_boss" if (room.is_boss_room and not room.cleared) else "bgm_dungeon")

        # Encontrar la puerta por la que entramos (opuesta a la dirección de movimiento)
        opposite = {"N": "S", "S": "N", "E": "W", "W": "E"}
        entry_door = None
        if entered_from:
            entry_dir = opposite[entered_from]
            for d in room.door_triggers:
                if d.direction == entry_dir:
                    entry_door = d
                    break

        for idx, player in enumerate(self.player_list):
            offset = (idx - 1) * 24
            if entry_door:
                if entered_from == "N":
                    player.center_x = entry_door.center_x + offset
                    player.center_y = entry_door.center_y + TILE_SIZE * 1.2
                elif entered_from == "S":
                    player.center_x = entry_door.center_x + offset
                    player.center_y = entry_door.center_y - TILE_SIZE * 1.2
                elif entered_from == "E":
                    player.center_x = entry_door.center_x + TILE_SIZE * 1.2
                    player.center_y = entry_door.center_y + offset
                elif entered_from == "W":
                    player.center_x = entry_door.center_x - TILE_SIZE * 1.2
                    player.center_y = entry_door.center_y + offset

            if entered_from and player.is_alive:
                # Breve protección de spawn al cruzar puerta
                player.invuln_timer = max(player.invuln_timer, 0.6)
            self.player_physics.append((player, arcade.PhysicsEngineSimple(player, room.wall_list)))

        for comp in self.companion_list:
            comp.center_x = comp.owner.center_x - 28
            comp.center_y = comp.owner.center_y - 28

        # Cargar enemigos con arquetipos tácticos y dificultad escalada por nivel
        if not room.cleared and not room.is_boss_room:
            archetypes = ["melee", "flanker", "ranged"]
            for idx, (sx, sy) in enumerate(room.enemy_spawns):
                e_type = archetypes[idx % len(archetypes)] if len(room.enemy_spawns) >= 3 else random.choice(archetypes)
                enemy = Enemy(
                    sx,
                    sy,
                    enemy_type=e_type,
                    hp_scale=scaling["enemy_hp_scale"],
                    damage_scale=scaling["enemy_damage_scale"],
                    speed_scale=scaling["enemy_speed_scale"],
                    proj_speed_scale=scaling["projectile_speed_scale"],
                    proj_damage=scaling["mage_proj_damage"],
                    proj_size=scaling["mage_proj_size"],
                )
                self.enemy_list.append(enemy)
                self.enemy_physics.append((enemy, arcade.PhysicsEngineSimple(enemy, room.wall_list)))

        # Cargar trampas de la sala
        for cfg in room.trap_configs:
            t_type = cfg["type"]
            if t_type == "crusher":
                self.crusher_list.append(
                    CrushingWall(cfg["x"], cfg["start_y"], cfg["width"], cfg["min_y"], cfg.get("speed", 0.85))
                )
            elif t_type == "arrow_box":
                self.arrow_trap_list.append(
                    ArrowTrap(
                        cfg["x"],
                        cfg["y"],
                        cfg["dx"],
                        cfg["dy"],
                        cfg.get("interval", 1.5),
                        speed=cfg.get("speed", 6.5),
                        damage=cfg.get("damage", 20),
                    )
                )
            elif t_type == "fireball":
                self.fireball_list.append(
                    BouncingFireball(
                        cfg["x"],
                        cfg["y"],
                        cfg["vx"],
                        cfg["vy"],
                        cfg.get("size", 22),
                        damage=cfg.get("damage", 20),
                    )
                )

    def _shoot_spell(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_shoot():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.18)
        if player.element == "caballero":
            attack = MeleeSlash(player, target_x, target_y, player.damage)
            audio.play_sfx("melee", volume=0.45)
        else:
            attack = Spell(
                player.center_x, player.center_y,
                target_x, target_y,
                SPELL_SPEED, player.spell_color, player.damage, player.element
            )
            audio.play_sfx("spell", volume=0.38)
        self.spell_list.append(attack)
        player.reset_cooldown()

    def _use_special_ability(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_use_special():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.28)

        el = player.element
        room = self.dungeon.current_room
        if el == "naturaleza":
            audio.play_sfx("heal", volume=0.55)
            self.vfx.ring_burst(player.center_x, player.center_y, arcade.color.SPRING_GREEN, count=18, speed=175)
            for ally in self.player_list:
                if math.hypot(ally.center_x - player.center_x, ally.center_y - player.center_y) <= HEAL_RADIUS:
                    was_dead = not ally.is_alive
                    ally.heal(35)
                    self.vfx.spawn_text(
                        "¡REVIVIDO!" if was_dead else "+35 HP",
                        ally.center_x, ally.top + 10, arcade.color.SPRING_GREEN, 12
                    )
        elif el == "fuego":
            audio.play_sfx("special", volume=0.5)
            big_spell = Spell(
                player.center_x, player.center_y, target_x, target_y,
                SPELL_SPEED * 0.85, arcade.color.GOLD, player.damage * 2, el, size=26
            )
            self.spell_list.append(big_spell)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.ORANGE_RED, count=10, speed=120)
        elif el == "oscuridad":
            audio.play_sfx("special", volume=0.5)
            base_angle = math.atan2(target_y - player.center_y, target_x - player.center_x)
            for offset in (-0.25, 0, 0.25):
                tx = player.center_x + math.cos(base_angle + offset) * 100
                ty = player.center_y + math.sin(base_angle + offset) * 100
                bolt = Spell(
                    player.center_x, player.center_y, tx, ty,
                    SPELL_SPEED * 1.3, arcade.color.MAGENTA, player.damage, el, size=12
                )
                self.spell_list.append(bolt)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.BLUE_VIOLET, count=10, speed=130)
        elif el == "rayo":
            # Rayo direccional perforante de alto poder que atraviesa múltiples enemigos
            beam_damage = max(30, int(round(player.damage * 2.4)))
            beam = LightningBeam(
                player.center_x,
                player.center_y,
                target_x,
                target_y,
                room=room,
                damage=beam_damage,
            )
            self.beam_list.append(beam)
            audio.play_sfx("boss_ray", volume=0.55)
            self.vfx.add_shake(6.0, 0.22)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.YELLOW, count=10, speed=150)

            for enemy in list(self.enemy_list):
                if beam.hits_point(enemy.center_x, enemy.center_y, extra_radius=22.0):
                    died = enemy.apply_element_hit("rayo", beam_damage)
                    enemy.apply_knockback(player.center_x, player.center_y, 26, room.wall_list)
                    if enemy.last_reaction_triggered:
                        audio.play_sfx("reaction", volume=0.6)
                        self.vfx.ring_burst(enemy.center_x, enemy.center_y, arcade.color.GOLD, count=14, speed=180)
                        self.vfx.spawn_text(
                            f"-{enemy.last_damage_taken} {enemy.last_reaction_triggered}",
                            enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13
                        )
                    else:
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.YELLOW, count=10, speed=145)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.YELLOW, 13)
                    if died:
                        audio.play_sfx("enemy_death", volume=0.45)
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=14, speed=165)
                        enemy.remove_from_sprite_lists()
                        self.enemies_defeated += 1
                        self.stage_enemies_defeated += 1

            if self.boss_encounter:
                boss = self.boss_encounter.boss
                if beam.hits_point(boss.center_x, boss.center_y, extra_radius=46.0):
                    _, dealt, blocked = self.boss_encounter.try_damage_boss("rayo", beam_damage)
                    if blocked:
                        self.vfx.burst(boss.center_x, boss.center_y, arcade.color.CYAN, count=8, speed=110)
                        self.vfx.spawn_text("¡INMUNE!", boss.center_x, boss.center_y + 18, arcade.color.CYAN, 12)
                    elif boss.last_reaction_triggered:
                        audio.play_sfx("reaction", volume=0.6)
                        self.vfx.ring_burst(boss.center_x, boss.center_y, arcade.color.GOLD, count=16, speed=190)
                        self.vfx.spawn_text(f"-{dealt} {boss.last_reaction_triggered}", boss.center_x, boss.center_y + 18, arcade.color.GOLD, 14)
                    else:
                        self.vfx.burst(boss.center_x, boss.center_y, arcade.color.YELLOW, count=12, speed=160)
                        self.vfx.spawn_text(f"-{dealt}", boss.center_x, boss.center_y + 14, arcade.color.YELLOW, 14)

                for t in list(self.boss_encounter.tentacle_list):
                    if beam.hits_point(t.center_x, t.center_y, extra_radius=24.0):
                        died = t.apply_element_hit("rayo", beam_damage)
                        self.vfx.burst(t.center_x, t.center_y, arcade.color.YELLOW, count=10, speed=140)
                        self.vfx.spawn_text(f"-{beam_damage}", t.center_x, t.top + 8, arcade.color.YELLOW, 12)
                        if died:
                            audio.play_sfx("enemy_death", volume=0.4)
                            t.remove_from_sprite_lists()
        elif el == "caballero":
            # Escudo Rúnico de Jock: invulnerable a ataques enemigos, proyectiles, trampas de dardos/fuego y jefe
            player.activate_runic_shield(duration=3.2)
            audio.play_sfx("special", volume=0.6)
            self.vfx.ring_burst(player.center_x, player.center_y, arcade.color.CYAN, count=22, speed=175)
            self.vfx.spawn_text("¡ESCUDO RÚNICO!", player.center_x, player.top + 14, arcade.color.CYAN, 12, lifetime=1.0)
            self.vfx.add_shake(4.5, 0.16)
            for enemy in list(self.enemy_list):
                dist = math.hypot(enemy.center_x - player.center_x, enemy.center_y - player.center_y)
                if 0 < dist < 135:
                    enemy.apply_knockback(player.center_x, player.center_y, 60, room.wall_list)
                    died = enemy.apply_element_hit("caballero", 15)
                    self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.LIGHT_STEEL_BLUE, 11)
                    if died:
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=14, speed=160)
                        audio.play_sfx("enemy_death", volume=0.45)
                        enemy.remove_from_sprite_lists()
                        self.enemies_defeated += 1
                        self.stage_enemies_defeated += 1

        player.reset_special_cooldown()

    def _finish_game(self, victory: bool):
        rooms_cleared = sum(1 for r in self.dungeon.rooms.values() if r.cleared)
        total_chests = sum(1 for r in self.dungeon.rooms.values() if r.chest is not None)
        stats = {
            "stage": self.stage,
            "rooms_cleared": rooms_cleared,
            "total_rooms": len(self.dungeon.rooms),
            "enemies_defeated": self.enemies_defeated,
            "chests_opened": self.chests_opened,
            "total_chests": total_chests,
            "gold_earned": self.total_gold_earned,
        }
        self._broadcast_snapshot(view_mode="end", meta=stats)
        self.window.show_view(EndGameView(victory, stats, self.team_config, self.controllers, server=self.server))

    def _open_stage_summary(self):
        rooms_cleared = sum(1 for r in self.dungeon.rooms.values() if r.cleared)
        total_stage_chests = sum(1 for r in self.dungeon.rooms.values() if r.chest is not None)
        summary = {
            "stage": self.stage,
            "rooms_cleared": rooms_cleared,
            "total_rooms": len(self.dungeon.rooms),
            "stage_enemies": self.stage_enemies_defeated,
            "total_enemies": self.enemies_defeated,
            "stage_chests": self.stage_chests_opened,
            "total_stage_chests": total_stage_chests,
            "stage_gold": self.stage_gold_earned,
        }
        self._broadcast_snapshot(view_mode="stage_summary", meta=summary)
        self.window.show_view(StageSummaryView(self, summary))

    def _open_room_chest(self, room):
        if not room.chest or room.chest.state != "closed":
            return False
        gold, message = room.chest.open_chest(self.player_list)
        if gold > 0:
            self.chests_opened += 1
            self.stage_chests_opened += 1
            self.total_gold_earned += gold
            self.stage_gold_earned += gold
            audio.play_sfx("chest_open", volume=0.6)
            self.vfx.ring_burst(room.chest.center_x, room.chest.center_y, arcade.color.GOLD, count=18, speed=150)
            self.vfx.spawn_text(f"+{gold} ORO", room.chest.center_x, room.chest.top + 12, arcade.color.GOLD, 14, lifetime=1.1)
            self.reward_banner.show(message, duration=2.8, color=arcade.color.GOLD)
            self._emit_net({"t": "sfx", "n": "chest_open", "v": 0.6})
            self._emit_net({"t": "ring", "x": room.chest.center_x, "y": room.chest.center_y, "c": [255, 215, 0]})
            self._emit_net({"t": "banner", "m": message, "d": 2.8, "c": [255, 215, 0]})
            return True
        return False

    def _damage_player(
        self,
        player: AngelPlayer,
        amount: int,
        burst_color=arcade.color.RED_ORANGE,
        shake: float = 4.5,
        source: str = "normal",
    ):
        dmg = player.take_damage(amount, source=source)
        if dmg > 0:
            audio.play_sfx("player_hit", volume=0.55)
            self.vfx.burst(player.center_x, player.center_y, burst_color, count=10, speed=125)
            self.vfx.spawn_text(f"-{dmg}", player.center_x, player.top + 10, arcade.color.RED_ORANGE, 13)
            self.vfx.add_shake(shake, 0.18)
        elif player.was_last_hit_blocked and player.block_feedback_cooldown <= 0:
            player.block_feedback_cooldown = 0.35
            audio.play_sfx("hit", volume=0.38)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.CYAN, count=8, speed=125, size=10)
            self.vfx.spawn_text("¡BLOQUEADO!", player.center_x, player.top + 12, arcade.color.CYAN, 11)
        return dmg

    def _use_player_potion(self, player: AngelPlayer) -> bool:
        ok, msg, target = player.use_potion(self.player_list)
        if ok and target is not None:
            audio.play_sfx("heal", volume=0.55)
            self.vfx.ring_burst(target.center_x, target.center_y, arcade.color.SPRING_GREEN, count=14, speed=140, size=10)
            self.vfx.spawn_text(msg, target.center_x, target.top + 12, arcade.color.SPRING_GREEN, 13)
            return True
        if player.potions > 0 and msg:
            self.vfx.spawn_text(msg, player.center_x, player.top + 12, arcade.color.LIGHT_GRAY, 10)
        return False

    def _try_interact(self, trigger_player: AngelPlayer | None = None) -> bool:
        room = self.dungeon.current_room
        if room.chest and room.chest.state == "closed" and room.chest.is_player_nearby(self.player_list):
            if self._open_room_chest(room):
                return True

        if room.shopkeeper:
            nearby_player = room.shopkeeper.get_nearby_player(self.player_list)
            if nearby_player is not None:
                idx = list(self.player_list).index(nearby_player)
                self.window.show_view(ShopView(self, initial_player_idx=idx))
                return True

        if trigger_player is not None:
            return self._use_player_potion(trigger_player)
        return False

    def _update_inputs(self):
        for player in self.player_list:
            if player.input_type == "kb1":
                dx = (1 if arcade.key.D in self.keys_pressed else 0) - (1 if arcade.key.A in self.keys_pressed else 0)
                dy = (1 if arcade.key.W in self.keys_pressed else 0) - (1 if arcade.key.S in self.keys_pressed else 0)
                player.set_movement(dx, dy)
            elif player.input_type == "kb2":
                dx = (1 if arcade.key.RIGHT in self.keys_pressed else 0) - (1 if arcade.key.LEFT in self.keys_pressed else 0)
                dy = (1 if arcade.key.UP in self.keys_pressed else 0) - (1 if arcade.key.DOWN in self.keys_pressed else 0)
                player.set_movement(dx, dy)
            elif player.input_type == "net":
                inp = self._net_inputs.get(player.player_id)
                if inp:
                    player.set_movement(inp["dx"], inp["dy"])
                    if inp.get("sh"):
                        self._shoot_spell(player, inp["ax"], inp["ay"])
                        inp["sh"] = False
                    if inp.get("sp"):
                        self._use_special_ability(player, inp["ax"], inp["ay"])
                        inp["sp"] = False
                    if inp.get("it"):
                        room = self.dungeon.current_room
                        if room.chest and room.chest.state == "closed" and room.chest.is_player_nearby(self.player_list):
                            self._open_room_chest(room)
                        else:
                            self._use_player_potion(player)
                        inp["it"] = False
                    if inp.get("pt"):
                        self._use_player_potion(player)
                        inp["pt"] = False
                else:
                    player.set_movement(0, 0)
            elif player.controller:
                ctrl = player.controller
                lx = ctrl.leftx if abs(ctrl.leftx) > CONTROLLER_DEADZONE else 0
                ly = -ctrl.lefty if abs(ctrl.lefty) > CONTROLLER_DEADZONE else 0
                player.set_movement(lx, ly)

                rx = ctrl.rightx if abs(ctrl.rightx) > CONTROLLER_DEADZONE else 0
                ry = -ctrl.righty if abs(ctrl.righty) > CONTROLLER_DEADZONE else 0
                if rx != 0 or ry != 0:
                    self._shoot_spell(player, player.center_x + rx * 100, player.center_y + ry * 100)
                elif ctrl.a:
                    self._shoot_spell(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                if ctrl.b:
                    self._use_special_ability(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                if getattr(ctrl, "x", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self._try_interact(trigger_player=player)
                if getattr(ctrl, "y", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self._use_player_potion(player)
                if getattr(ctrl, "start", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self.window.show_view(PauseView(self))
                    return

    def _get_nearest_alive_player(self, x: float, y: float):
        alive = [p for p in self.player_list if p.is_alive]
        if not alive:
            return None
        return min(alive, key=lambda p: math.hypot(p.center_x - x, p.center_y - y))

    def on_draw(self):
        self.clear()
        room = self.dungeon.current_room

        # Cámara del mundo (con screen shake)
        ox, oy = self.vfx.shake_offset
        self.world_camera.position = (SCREEN_WIDTH / 2 + ox, SCREEN_HEIGHT / 2 + oy)
        self.world_camera.use()

        # Dibujar elementos del mapa y decoración
        room.floor_list.draw()
        room.shadow_list.draw()
        room.door_triggers.draw()
        room.wall_list.draw()
        room.decor_list.draw()
        room.interactive_list.draw()

        # Dibujar trampas y Jefe
        self.crusher_list.draw()
        self.arrow_trap_list.draw()
        self.trap_projectile_list.draw()
        self.fireball_list.draw()
        if self.boss_encounter:
            self.boss_encounter.draw()
        if self.boss_portal:
            self.boss_portal_list.draw()
            self.boss_portal.draw_overlay(self.player_list)

        self.enemy_list.draw()
        self.enemy_projectile_list.draw()  # Dibujar proyectiles de los artilleros
        self.spell_list.draw()
        for beam in self.beam_list:
            beam.draw()
        self.companion_list.draw()
        self.player_list.draw()
        self.vfx.draw()

        for player in self.player_list:
            player.draw_hp_bar()
        for enemy in self.enemy_list:
            enemy.draw_hp_bar()

        if room.chest:
            room.chest.draw_prompt(self.player_list)
        if room.shopkeeper:
            room.shopkeeper.draw_overlay(self.player_list)

        # Cámara fija de UI (HUD gráfico, minimapa, banners y fade de transición)
        self.ui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.ui_camera.use()

        if self.hud:
            self.hud.draw(self.player_list, self.dungeon, len(self.enemy_list))
        self.reward_banner.draw()
        self.stage_welcome.draw()

        if self.room_fade_alpha > 1.0:
            arcade.draw_lbwh_rectangle_filled(
                0,
                0,
                SCREEN_WIDTH,
                SCREEN_HEIGHT,
                (10, 8, 16, int(min(255, self.room_fade_alpha))),
            )

    def on_update(self, delta_time: float):
        if not any(p.is_alive for p in self.player_list):
            self._finish_game(victory=False)
            return

        room = self.dungeon.current_room
        self._poll_network()
        self.reward_banner.update(delta_time)
        self.stage_welcome.update(delta_time)
        self.vfx.update(delta_time)
        if self.room_fade_alpha > 0:
            self.room_fade_alpha = max(0.0, self.room_fade_alpha - 950.0 * delta_time)
        if self.interact_cooldown > 0:
            self.interact_cooldown = max(0.0, self.interact_cooldown - delta_time)
        self._update_inputs()

        for player, engine in self.player_physics:
            player.update_timers(delta_time)
            engine.update()

        self.spell_list.update(delta_time)
        self.enemy_projectile_list.update(delta_time)
        for beam in list(self.beam_list):
            if not beam.update(delta_time):
                self.beam_list.remove(beam)

        for comp in self.companion_list:
            if comp.update_ai(delta_time, self.enemy_list):
                self.enemies_defeated += 1
                self.stage_enemies_defeated += 1

        # Actualizar trampas
        for crusher in self.crusher_list:
            crusher.update_trap(delta_time, room.wall_list)
        for box in self.arrow_trap_list:
            box.update_trap(delta_time, self.trap_projectile_list)
        for fb in self.fireball_list:
            fb.update_trap(delta_time, room.wall_list, vfx=self.vfx)
        self.trap_projectile_list.update(delta_time)

        # Actualizar Jefe Final
        if self.boss_encounter:
            self.boss_encounter.update(delta_time, self.player_list, wall_list=room.wall_list, vfx=self.vfx)
            boss_banner = self.boss_encounter.pop_banner()
            if boss_banner:
                self.reward_banner.show(boss_banner[0], duration=2.4, color=boss_banner[1])
            for comp in self.companion_list:
                comp.update_ai(delta_time, self.boss_encounter.tentacle_list)
            if self.boss_encounter.is_defeated:
                room.unlock_doors()
                self.boss_encounter = None
                # Revivir aliados caídos con 35% HP para que todo el equipo cruce al siguiente nivel
                for p in self.player_list:
                    if not p.is_alive:
                        p.hp = max(1, int(p.max_hp * 0.35))
                        p.alpha = 255
                self.boss_portal = BossExitPortal(next_stage=self.stage + 1)
                self.boss_portal_list = arcade.SpriteList()
                self.boss_portal_list.append(self.boss_portal)
                audio.play_sfx("door_unlock", volume=0.65)
                audio.play_music("bgm_dungeon")
                self.vfx.ring_burst(self.boss_portal.center_x, self.boss_portal.center_y, arcade.color.GOLD, count=26, speed=200, size=16)
                self.reward_banner.show(
                    f"¡Jefe derrotado! Todos a la Puerta Grande para pasar al Nivel {self.stage + 1}",
                    duration=4.0,
                    color=arcade.color.GOLD,
                )

        # Puerta Grande detrás del Jefe: requiere a todos los jugadores dentro para descender
        if self.boss_portal:
            self.boss_portal.update_portal(delta_time)
            if self.boss_portal.all_players_inside(self.player_list):
                self._open_stage_summary()
                return

        # Destruir flechas de trampas que chocan con muros
        for arrow in list(self.trap_projectile_list):
            if arcade.check_for_collision_with_list(arrow, room.wall_list):
                arrow.remove_from_sprite_lists()

        # Colisiones de proyectiles enemigos (magos/artilleros) con muros y jugadores
        for e_proj in list(self.enemy_projectile_list):
            if e_proj.trail_timer >= 0.06:
                e_proj.trail_timer = 0.0
                self.vfx.burst(e_proj.center_x, e_proj.center_y, arcade.color.ORANGE_RED, count=1, speed=35, size=8, lifetime=0.18)
            if (
                arcade.check_for_collision_with_list(e_proj, room.wall_list)
                or e_proj.center_x < 0 or e_proj.center_x > SCREEN_WIDTH
                or e_proj.center_y < 0 or e_proj.center_y > SCREEN_HEIGHT
            ):
                e_proj.remove_from_sprite_lists()
                continue

            for player in self.player_list:
                if player.is_alive and arcade.check_for_collision(e_proj, player):
                    self._damage_player(player, e_proj.damage)
                    e_proj.remove_from_sprite_lists()
                    break

        # Colisiones de jugadores con trampas
        for player in self.player_list:
            if not player.is_alive:
                continue
            if arcade.check_for_collision_with_list(player, self.crusher_list):
                player.invuln_timer = 0
                self._damage_player(player, 9999, shake=9.0, source="crusher")
                continue
            hit_arrows = arcade.check_for_collision_with_list(player, self.trap_projectile_list)
            if hit_arrows:
                self._damage_player(player, hit_arrows[0].damage)
                hit_arrows[0].remove_from_sprite_lists()
            hit_fb = arcade.check_for_collision_with_list(player, self.fireball_list)
            if hit_fb:
                self._damage_player(player, hit_fb[0].damage, burst_color=arcade.color.ORANGE, shake=6.0)

        # Enemigos con IA táctica (melee, flanker, ranged)
        for enemy, engine in list(self.enemy_physics):
            if enemy not in self.enemy_list:
                continue
            if enemy.update_status(delta_time):
                enemy.remove_from_sprite_lists()
                self.enemies_defeated += 1
                self.stage_enemies_defeated += 1
                continue
            target = self._get_nearest_alive_player(enemy.center_x, enemy.center_y)
            if target:
                enemy.chase_or_tactics(
                    target.center_x,
                    target.center_y,
                    room.wall_list,
                    self.enemy_projectile_list,
                    room=room,
                )
            engine.update()

        for player in self.player_list:
            if not player.is_alive:
                continue
            hit_enemies_touch = arcade.check_for_collision_with_list(player, self.enemy_list)
            if hit_enemies_touch:
                self._damage_player(player, hit_enemies_touch[0].contact_damage)

        # Colisiones de hechizos de los jugadores
        for spell in list(self.spell_list):
            hit_enemies = arcade.check_for_collision_with_list(spell, self.enemy_list)

            if hit_enemies:
                for enemy in hit_enemies:
                    if spell.is_melee:
                        if enemy in spell.hit_targets:
                            continue
                        spell.hit_targets.add(enemy)
                    died = enemy.apply_element_hit(spell.element, spell.damage)
                    kb = 22 if spell.is_melee else 10
                    enemy.apply_knockback(spell.center_x, spell.center_y, kb, room.wall_list)
                    if enemy.last_reaction_triggered:
                        audio.play_sfx("reaction", volume=0.58)
                        self.vfx.ring_burst(enemy.center_x, enemy.center_y, arcade.color.GOLD, count=14, speed=170)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken} {enemy.last_reaction_triggered}", enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13)
                        self.vfx.add_shake(4.5, 0.15)
                    else:
                        audio.play_sfx("hit", volume=0.4)
                        self.vfx.burst(enemy.center_x, enemy.center_y, spell.spell_color, count=7, speed=110, size=10)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.WHITE, 11)
                    if died:
                        audio.play_sfx("enemy_death", volume=0.45)
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=16, speed=165, size=14)
                        enemy.remove_from_sprite_lists()
                        self.enemies_defeated += 1
                        self.stage_enemies_defeated += 1
                if not spell.is_melee:
                    spell.remove_from_sprite_lists()
                    continue

            if self.boss_encounter:
                if arcade.check_for_collision_with_list(spell, self.boss_encounter.boss_list):
                    if not spell.is_melee or self.boss_encounter.boss not in spell.hit_targets:
                        if spell.is_melee:
                            spell.hit_targets.add(self.boss_encounter.boss)
                        boss = self.boss_encounter.boss
                        _, dealt, blocked = self.boss_encounter.try_damage_boss(spell.element, spell.damage)
                        if blocked:
                            audio.play_sfx("hit", volume=0.25)
                            self.vfx.burst(spell.center_x, spell.center_y, arcade.color.CYAN, count=6, speed=95, size=9)
                            self.vfx.spawn_text("¡INMUNE!", spell.center_x, spell.center_y + 14, arcade.color.CYAN, 11)
                        elif boss.last_reaction_triggered:
                            audio.play_sfx("reaction", volume=0.6)
                            self.vfx.ring_burst(spell.center_x, spell.center_y, arcade.color.GOLD, count=16, speed=180)
                            self.vfx.spawn_text(f"-{dealt} {boss.last_reaction_triggered}", spell.center_x, spell.center_y + 16, arcade.color.GOLD, 14)
                            self.vfx.add_shake(5.0, 0.18)
                        else:
                            audio.play_sfx("hit", volume=0.4)
                            self.vfx.burst(spell.center_x, spell.center_y, spell.spell_color, count=8, speed=120, size=11)
                            self.vfx.spawn_text(f"-{dealt}", spell.center_x, spell.center_y + 12, arcade.color.YELLOW, 12)
                    if not spell.is_melee:
                        spell.remove_from_sprite_lists()
                        continue

                hit_tents = arcade.check_for_collision_with_list(spell, self.boss_encounter.tentacle_list)
                if hit_tents:
                    for t in hit_tents:
                        if spell.is_melee:
                            if t in spell.hit_targets:
                                continue
                            spell.hit_targets.add(t)
                        died = t.apply_element_hit(spell.element, spell.damage)
                        audio.play_sfx("hit", volume=0.35)
                        self.vfx.burst(t.center_x, t.center_y, arcade.color.DODGER_BLUE, count=8, speed=120)
                        if died:
                            audio.play_sfx("enemy_death", volume=0.4)
                            t.remove_from_sprite_lists()
                    if not spell.is_melee:
                        spell.remove_from_sprite_lists()
                        continue

            if not spell.is_melee:
                hit_walls = arcade.check_for_collision_with_list(spell, room.wall_list)
                if hit_walls or (
                    spell.center_x < 0 or spell.center_x > SCREEN_WIDTH or
                    spell.center_y < 0 or spell.center_y > SCREEN_HEIGHT
                ):
                    if hit_walls:
                        self.vfx.burst(spell.center_x, spell.center_y, spell.spell_color, count=5, speed=85, size=8, lifetime=0.22)
                    spell.remove_from_sprite_lists()

        # Desbloquear puertas y cofre en salas normales
        if not room.cleared and not room.is_boss_room and len(self.enemy_list) == 0:
            room.unlock_doors()
            audio.play_sfx("door_unlock", volume=0.55)
            if room.chest and room.chest.state == "closed":
                self.reward_banner.show("¡Sala limpia! El cofre del tesoro se ha desbloqueado", duration=2.2, color=arcade.color.LIME_GREEN)

        # Abrir cofre al tocarlo directamente (además de E / X)
        if room.chest and room.chest.state == "closed":
            for player in self.player_list:
                if player.is_alive and arcade.check_for_collision(player, room.chest):
                    self._open_room_chest(room)
                    break

        # Cruzar puerta
        if room.cleared:
            for player in self.player_list:
                if not player.is_alive:
                    continue
                hit_doors = arcade.check_for_collision_with_list(player, room.door_triggers)
                if hit_doors:
                    direction = hit_doors[0].direction
                    if self.dungeon.move_to(direction):
                        self._load_current_room(entered_from=direction)
                        break

        if self.server is not None:
            self._net_broadcast_timer += delta_time
            if self._net_broadcast_timer >= 1 / 30:
                self._net_broadcast_timer = 0.0
                self._broadcast_snapshot()

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_x = x
        self.mouse_y = y

    def on_key_press(self, key, modifiers):
        self.keys_pressed.add(key)

        if key == arcade.key.ESCAPE:
            self.window.show_view(PauseView(self))
            return
        if key == arcade.key.SPACE:
            self._use_special_ability(self.player_list[0], self.mouse_x, self.mouse_y)
        elif key == arcade.key.E:
            self._try_interact(trigger_player=self.player_list[0])
        elif key == arcade.key.Q:
            self._use_player_potion(self.player_list[0])
        elif key == arcade.key.RSHIFT:
            p2 = next((p for p in self.player_list if p.input_type == "kb2"), self.player_list[0])
            self._try_interact(trigger_player=p2)
        elif key == arcade.key.M:
            muted = audio.toggle_mute()
            self.reward_banner.show(
                "Audio silenciado (M)" if muted else "Audio activado (M)",
                duration=1.6,
                color=arcade.color.LIGHT_GRAY if muted else arcade.color.LIME_GREEN,
            )

        for player in self.player_list:
            if player.input_type == "kb2":
                if key == arcade.key.J:
                    self._shoot_spell(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == arcade.key.K:
                    self._use_special_ability(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == arcade.key.L:
                    self._use_player_potion(player)

    def on_key_release(self, key, modifiers):
        self.keys_pressed.discard(key)

    def on_mouse_press(self, x, y, button, modifiers):
        p1 = self.player_list[0]
        if button == arcade.MOUSE_BUTTON_LEFT:
            self._shoot_spell(p1, x, y)
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            self._use_special_ability(p1, x, y)


def main():
    window = arcade.Window(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)

    controllers = []
    for ctrl in arcade.get_controllers():
        try:
            ctrl.open()
            controllers.append(ctrl)
        except Exception:
            pass

    window.show_view(MainMenuView(controllers))
    arcade.run()


if __name__ == "__main__":
    main()