import math
import random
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
)
from src.dungeon import room
from src.dungeon.dungeon import Dungeon
from src.dungeon.traps import CrushingWall, ArrowTrap, BouncingFireball
from src.entities.player import AngelPlayer
from src.entities.spell import Spell, MeleeSlash
from src.entities.enemy import Enemy, EnemyProjectile
from src.entities.companion import NatureCompanion
from src.entities.boss import BossEncounter
from src.entities.treasure import RewardBanner
from src.views.lobby_view import LobbyView
from src.views.end_view import EndGameView
from src.views.shop_view import ShopView


class GameView(arcade.View):
    def __init__(self, team_config: list, controllers: list):
        super().__init__()
        self.team_config = team_config
        self.controllers = controllers

        self.dungeon = None
        self.player_list = None
        self.companion_list = None
        self.player_physics = []
        self.spell_list = None
        self.enemy_list = None
        self.enemy_physics = []
        self.enemy_projectile_list = None  # Nueva lista para proyectiles de artilleros

        # Listas de trampas y Jefe
        self.crusher_list = None
        self.arrow_trap_list = None
        self.trap_projectile_list = None
        self.fireball_list = None
        self.boss_encounter = None

        self.keys_pressed = set()
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()

        self.hud_text = arcade.Text("", 15, SCREEN_HEIGHT - 28, arcade.color.WHITE, 12)

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR
        self.keys_pressed.clear()

    def setup(self):
        self.dungeon = Dungeon()
        self.player_list = arcade.SpriteList()
        self.companion_list = arcade.SpriteList()
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()

        for idx, cfg in enumerate(self.team_config):
            px = SCREEN_WIDTH / 2 + (idx - 1) * 40
            py = SCREEN_HEIGHT / 2
            player = AngelPlayer(player_id=cfg["id"], element=cfg["element"], x=px, y=py)
            player.input_type = cfg["input_type"]
            player.controller = cfg["controller"]
            self.player_list.append(player)

            if player.element == "naturaleza":
                self.companion_list.append(NatureCompanion(owner=player))

        self._load_current_room()

    def _load_current_room(self, entered_from: str = None):
        room = self.dungeon.current_room
        self.spell_list = arcade.SpriteList()
        self.enemy_list = arcade.SpriteList()
        self.enemy_physics = []
        self.enemy_projectile_list = arcade.SpriteList()
        self.player_physics = []

        self.crusher_list = arcade.SpriteList()
        self.arrow_trap_list = arcade.SpriteList()
        self.trap_projectile_list = arcade.SpriteList()
        self.fireball_list = arcade.SpriteList()
        self.boss_encounter = BossEncounter() if (room.is_boss_room and not room.cleared) else None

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

            self.player_physics.append((player, arcade.PhysicsEngineSimple(player, room.wall_list)))

        for comp in self.companion_list:
            comp.center_x = comp.owner.center_x - 28
            comp.center_y = comp.owner.center_y - 28

        # Cargar enemigos con arquetipos tácticos variados
        if not room.cleared and not room.is_boss_room:
            archetypes = ["melee", "flanker", "ranged"]
            for idx, (sx, sy) in enumerate(room.enemy_spawns):
                # Rotar o asignar aleatoriamente los roles tácticos
                e_type = archetypes[idx % len(archetypes)] if len(room.enemy_spawns) >= 3 else random.choice(archetypes)
                enemy = Enemy(sx, sy, enemy_type=e_type)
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
                    ArrowTrap(cfg["x"], cfg["y"], cfg["dx"], cfg["dy"], cfg.get("interval", 1.5))
                )
            elif t_type == "fireball":
                self.fireball_list.append(
                    BouncingFireball(cfg["x"], cfg["y"], cfg["vx"], cfg["vy"], cfg.get("size", 22))
                )

    def _shoot_spell(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_shoot():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.18)
        if player.element == "caballero":
            attack = MeleeSlash(player, target_x, target_y, player.damage)
        else:
            attack = Spell(
                player.center_x, player.center_y,
                target_x, target_y,
                SPELL_SPEED, player.spell_color, player.damage, player.element
            )
        self.spell_list.append(attack)
        player.reset_cooldown()

    def _use_special_ability(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_use_special():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.28)

        el = player.element
        if el == "naturaleza":
            for ally in self.player_list:
                if math.hypot(ally.center_x - player.center_x, ally.center_y - player.center_y) <= HEAL_RADIUS:
                    ally.heal(35)
        elif el == "fuego":
            big_spell = Spell(
                player.center_x, player.center_y, target_x, target_y,
                SPELL_SPEED * 0.85, arcade.color.GOLD, player.damage * 2, el, size=26
            )
            self.spell_list.append(big_spell)
        elif el == "oscuridad":
            base_angle = math.atan2(target_y - player.center_y, target_x - player.center_x)
            for offset in (-0.25, 0, 0.25):
                tx = player.center_x + math.cos(base_angle + offset) * 100
                ty = player.center_y + math.sin(base_angle + offset) * 100
                bolt = Spell(
                    player.center_x, player.center_y, tx, ty,
                    SPELL_SPEED * 1.3, arcade.color.MAGENTA, player.damage, el, size=12
                )
                self.spell_list.append(bolt)
        elif el == "rayo":
            for enemy in self.enemy_list:
                dx = enemy.center_x - player.center_x
                dy = enemy.center_y - player.center_y
                dist = math.hypot(dx, dy)
                if 0 < dist < 180:
                    enemy.center_x += (dx / dist) * 70
                    enemy.center_y += (dy / dist) * 70
        elif el == "caballero":
            player.invuln_timer = 2.0
            for enemy in list(self.enemy_list):
                dx = enemy.center_x - player.center_x
                dy = enemy.center_y - player.center_y
                dist = math.hypot(dx, dy)
                if 0 < dist < 170:
                    enemy.center_x += (dx / dist) * 85
                    enemy.center_y += (dy / dist) * 85
                    if enemy.apply_element_hit("caballero", 25):
                        enemy.remove_from_sprite_lists()
                        self.enemies_defeated += 1

        player.reset_special_cooldown()

    def _finish_game(self, victory: bool):
        rooms_cleared = sum(1 for r in self.dungeon.rooms.values() if r.cleared)
        total_chests = sum(1 for r in self.dungeon.rooms.values() if r.chest is not None)
        stats = {
            "rooms_cleared": rooms_cleared,
            "total_rooms": len(self.dungeon.rooms),
            "enemies_defeated": self.enemies_defeated,
            "chests_opened": self.chests_opened,
            "total_chests": total_chests,
            "gold_earned": self.total_gold_earned,
        }
        self.window.show_view(EndGameView(victory, stats, self.team_config, self.controllers))

    def _open_room_chest(self, room):
        if not room.chest or room.chest.state != "closed":
            return False
        gold, message = room.chest.open_chest(self.player_list)
        if gold > 0:
            self.chests_opened += 1
            self.total_gold_earned += gold
            self.reward_banner.show(message, duration=2.8, color=arcade.color.GOLD)
            return True
        return False

    def _try_interact(self):
        room = self.dungeon.current_room
        if room.chest and room.chest.state == "closed" and room.chest.is_player_nearby(self.player_list):
            if self._open_room_chest(room):
                return

        if room.shopkeeper:
            nearby_player = room.shopkeeper.get_nearby_player(self.player_list)
            if nearby_player is not None:
                idx = list(self.player_list).index(nearby_player)
                self.window.show_view(ShopView(self, initial_player_idx=idx))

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
                    self._try_interact()

    def _get_nearest_alive_player(self, x: float, y: float):
        alive = [p for p in self.player_list if p.is_alive]
        if not alive:
            return None
        return min(alive, key=lambda p: math.hypot(p.center_x - x, p.center_y - y))

    def on_draw(self):
        self.clear()
        room = self.dungeon.current_room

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

        self.enemy_list.draw()
        self.enemy_projectile_list.draw()  # Dibujar proyectiles de los artilleros
        self.spell_list.draw()
        self.companion_list.draw()
        self.player_list.draw()

        for player in self.player_list:
            player.draw_hp_bar()
        for enemy in self.enemy_list:
            enemy.draw_hp_bar()

        if room.chest:
            room.chest.draw_prompt(self.player_list)
        if room.shopkeeper:
            room.shopkeeper.draw_overlay(self.player_list)

        if room.is_boss_room:
            status = "JEFE FINAL"
        elif room.trap_configs:
            status = "TRAMPAS"
        elif room.cleared:
            status = "LIMPIA"
        else:
            status = f"Enemigos: {len(self.enemy_list)}"

        team_info = " | ".join([f"P{p.player_id}({p.element[:3].upper()}): {p.hp}HP {p.gold}g" for p in self.player_list])
        self.hud_text.text = f"Sala {room.coords} ({status}) | {team_info}"
        self.hud_text.draw()
        self.reward_banner.draw()

    def on_update(self, delta_time: float):
        if not any(p.is_alive for p in self.player_list):
            self._finish_game(victory=False)
            return

        room = self.dungeon.current_room
        self.reward_banner.update(delta_time)
        if self.interact_cooldown > 0:
            self.interact_cooldown = max(0.0, self.interact_cooldown - delta_time)
        self._update_inputs()

        for player, engine in self.player_physics:
            player.update_timers(delta_time)
            engine.update()

        self.spell_list.update(delta_time)
        self.enemy_projectile_list.update(delta_time)

        for comp in self.companion_list:
            if comp.update_ai(delta_time, self.enemy_list):
                self.enemies_defeated += 1

        # Actualizar trampas
        for crusher in self.crusher_list:
            crusher.update_trap(delta_time, room.wall_list)
        for box in self.arrow_trap_list:
            box.update_trap(delta_time, self.trap_projectile_list)
        for fb in self.fireball_list:
            fb.update_trap(delta_time, room.wall_list)
        self.trap_projectile_list.update(delta_time)

        # Actualizar Jefe Final
        if self.boss_encounter:
            self.boss_encounter.update(delta_time, self.player_list)
            for comp in self.companion_list:
                comp.update_ai(delta_time, self.boss_encounter.tentacle_list)
            if self.boss_encounter.is_defeated:
                room.unlock_doors()
                self.boss_encounter = None
                self._finish_game(victory=True)
                return

        # Destruir flechas de trampas que chocan con muros
        for arrow in list(self.trap_projectile_list):
            if arcade.check_for_collision_with_list(arrow, room.wall_list):
                arrow.remove_from_sprite_lists()

        # Colisiones de proyectiles enemigos (artilleros) con muros y jugadores
        for e_proj in list(self.enemy_projectile_list):
            if (
                arcade.check_for_collision_with_list(e_proj, room.wall_list)
                or e_proj.center_x < 0 or e_proj.center_x > SCREEN_WIDTH
                or e_proj.center_y < 0 or e_proj.center_y > SCREEN_HEIGHT
            ):
                e_proj.remove_from_sprite_lists()
                continue

            for player in self.player_list:
                if player.is_alive and arcade.check_for_collision(e_proj, player):
                    player.take_damage(e_proj.damage)
                    e_proj.remove_from_sprite_lists()
                    break

        # Colisiones de jugadores con trampas
        for player in self.player_list:
            if not player.is_alive:
                continue
            if arcade.check_for_collision_with_list(player, self.crusher_list):
                player.invuln_timer = 0
                player.take_damage(9999)
                continue
            hit_arrows = arcade.check_for_collision_with_list(player, self.trap_projectile_list)
            if hit_arrows:
                player.take_damage(hit_arrows[0].damage)
                hit_arrows[0].remove_from_sprite_lists()
            hit_fb = arcade.check_for_collision_with_list(player, self.fireball_list)
            if hit_fb:
                player.take_damage(hit_fb[0].damage)

        # Enemigos con IA táctica (melee, flanker, ranged)
        for enemy, engine in list(self.enemy_physics):
            if enemy not in self.enemy_list:
                continue
            if enemy.update_status(delta_time):
                enemy.remove_from_sprite_lists()
                self.enemies_defeated += 1
                continue
            target = self._get_nearest_alive_player(enemy.center_x, enemy.center_y)
            if target:
                enemy.chase_or_tactics(
                    target.center_x,
                    target.center_y,
                    room.wall_list,
                    self.enemy_projectile_list,
                )
            engine.update()

        for player in self.player_list:
            if player.is_alive and arcade.check_for_collision_with_list(player, self.enemy_list):
                player.take_damage(15)

        # Colisiones de hechizos de los jugadores
        for spell in list(self.spell_list):
            hit_enemies = arcade.check_for_collision_with_list(spell, self.enemy_list)

            if hit_enemies:
                for enemy in hit_enemies:
                    if spell.is_melee:
                        if enemy in spell.hit_targets:
                            continue
                        spell.hit_targets.add(enemy)
                    if enemy.apply_element_hit(spell.element, spell.damage):
                        enemy.remove_from_sprite_lists()
                        self.enemies_defeated += 1
                if not spell.is_melee:
                    spell.remove_from_sprite_lists()
                    continue

            if self.boss_encounter:
                if arcade.check_for_collision_with_list(spell, self.boss_encounter.boss_list):
                    if not spell.is_melee or self.boss_encounter.boss not in spell.hit_targets:
                        if spell.is_melee:
                            spell.hit_targets.add(self.boss_encounter.boss)
                        self.boss_encounter.boss.apply_element_hit(spell.element, spell.damage)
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
                        if t.apply_element_hit(spell.element, spell.damage):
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
                    spell.remove_from_sprite_lists()

        # Desbloquear puertas y cofre en salas normales
        if not room.cleared and not room.is_boss_room and len(self.enemy_list) == 0:
            room.unlock_doors()
            if room.chest and room.chest.state == "closed":
                self.reward_banner.show("¡Sala limpia! El cofre del tesoro se ha desbloqueado", duration=2.2, color=arcade.color.LIME_GREEN)
            if all(r.cleared for r in self.dungeon.rooms.values()):
                self._finish_game(victory=True)
                return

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

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_x = x
        self.mouse_y = y

    def on_key_press(self, key, modifiers):
        self.keys_pressed.add(key)

        if key == arcade.key.SPACE:
            self._use_special_ability(self.player_list[0], self.mouse_x, self.mouse_y)
        elif key in (arcade.key.E, arcade.key.RSHIFT):
            self._try_interact()

        for player in self.player_list:
            if player.input_type == "kb2":
                if key == arcade.key.J:
                    self._shoot_spell(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == arcade.key.K:
                    self._use_special_ability(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)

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

    window.show_view(LobbyView(controllers))
    arcade.run()


if __name__ == "__main__":
    main()