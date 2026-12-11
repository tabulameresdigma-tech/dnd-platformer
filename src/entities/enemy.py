import math
import arcade
from PIL import Image, ImageDraw
from src.graphics.animation import AnimatedSprite

_ENEMY_PROJ_TEX_CACHE: dict[int, arcade.Texture] = {}


def _get_mage_orb_texture(size: int = 28) -> arcade.Texture:
    size = max(24, int(size))
    if size in _ENEMY_PROJ_TEX_CACHE:
        return _ENEMY_PROJ_TEX_CACHE[size]

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2.0

    # Aura exterior arcana violeta-carmesí
    r1 = size * 0.47
    d.ellipse((c - r1, c - r1, c + r1, c + r1), fill=(155, 35, 210, 115))

    # Puntas de llama arcana giratorias (estrella de 6 picos)
    pts = []
    for i in range(12):
        ang = (i / 12.0) * math.tau
        rad = size * (0.46 if i % 2 == 0 else 0.28)
        pts.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
    d.polygon(pts, fill=(235, 70, 35, 225), outline=(255, 190, 90, 240))

    # Núcleo incandescente
    r2 = size * 0.24
    r3 = size * 0.12
    d.ellipse((c - r2, c - r2, c + r2, c + r2), fill=(255, 145, 45, 255))
    d.ellipse((c - r3, c - r3, c + r3, c + r3), fill=(255, 250, 220, 255))

    tex = arcade.Texture(name=f"mage_orb_{size}", image=img)
    _ENEMY_PROJ_TEX_CACHE[size] = tex
    return tex


class EnemyProjectile(arcade.Sprite):
    """Orbe mágico grande y giratorio disparado por enemigos magos/artilleros (escala por nivel)."""
    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        speed: float = 3.6,
        damage: int = 14,
        size: int = 28,
    ):
        super().__init__(_get_mage_orb_texture(size))
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.orb_size = size
        self.trail_timer = 0.0

        angle = math.atan2(target_y - y, target_x - x)
        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        self.angle += 280.0 * delta_time
        self.trail_timer += delta_time


class Enemy(AnimatedSprite):
    """Enemigo con arquetipos tácticos (melee, flanker, ranged), pathfinding BFS y estados elementales."""
    def __init__(
        self,
        x: float,
        y: float,
        enemy_type: str = "melee",
        hp_scale: float = 1.0,
        damage_scale: float = 1.0,
        speed_scale: float = 1.0,
        proj_speed_scale: float = 1.0,
        proj_damage: int | None = None,
        proj_size: int = 28,
    ):
        if enemy_type == "melee":
            fallback_color = arcade.color.CRIMSON
        elif enemy_type == "flanker":
            fallback_color = arcade.color.DARK_ORANGE
        else:  # ranged
            fallback_color = arcade.color.PURPLE

        super().__init__(
            sprite_dir=f"assets/sprites/enemies/{enemy_type}",
            display_size=50,
            hitbox_size=24,  # Compacto para rodear pilares sin engancharse
            fallback_color=fallback_color,
        )

        self.center_x = x
        self.center_y = y

        scaled_hp = max(30, int(round(60 * hp_scale)))
        self.hp = scaled_hp
        self.max_hp = scaled_hp
        self.speed = round(1.8 * speed_scale, 2)
        self.contact_damage = max(10, int(round(15 * damage_scale)))
        self.proj_damage = proj_damage if proj_damage is not None else max(14, int(round(14 * damage_scale)))
        self.proj_speed = round(3.6 * proj_speed_scale, 2)
        self.proj_size = proj_size
        self.enemy_type = enemy_type
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        # Control de ataques a distancia para arquetipos 'ranged' (escala cadencia por nivel)
        self.shoot_cooldown = 0.0
        self.shoot_interval = max(0.95, round(2.1 / max(1.0, speed_scale), 2))

        # Estados y reacciones elementales
        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.status_label = arcade.Text("", 0, 0, arcade.color.YELLOW, 9, anchor_x="center", bold=True)

        # Pathfinding / anti-atasco contra pilares
        self._last_pos = (x, y)
        self._stuck_timer = 0.0

    def _show_reaction(self, text: str):
        self.reaction_text = text
        self.reaction_timer = 1.0

    def update_status(self, delta_time: float) -> bool:
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= delta_time
        if self.reaction_timer > 0:
            self.reaction_timer -= delta_time
        if self.status_timer > 0:
            self.status_timer -= delta_time
            if self.status == "quemado":
                self.burn_tick += delta_time
                if self.burn_tick >= 0.5:
                    self.burn_tick = 0.0
                    self.hp = max(0, self.hp - 5)
                    self.trigger_hit_flash(0.1)
                    if self.hp <= 0:
                        return True
            if self.status_timer <= 0:
                self.status = None
                self.burn_tick = 0.0
        self.update_animation(delta_time)
        return self.hp <= 0

    def apply_element_hit(self, element: str, damage: int) -> bool:
        final_damage = damage
        self.last_reaction_triggered = ""

        if self.status == "enredado" and element == "fuego":
            final_damage += 30
            self.status = "quemado"
            self.status_timer = 3.0
            self.burn_tick = 0.0
            self.last_reaction_triggered = "¡INCENDIO!"
            self._show_reaction("¡INCENDIO! +30")
        elif self.status == "maldito" and element == "rayo":
            final_damage *= 2
            self.status = None
            self.status_timer = 0.0
            self.last_reaction_triggered = "¡TORMENTA!"
            self._show_reaction("¡TORMENTA! x2")
        elif self.status == "quemado" and element == "oscuridad":
            final_damage += 25
            self.status = None
            self.status_timer = 0.0
            self.last_reaction_triggered = "¡ECLIPSE!"
            self._show_reaction("¡ECLIPSE! +25")
        else:
            if element == "naturaleza":
                self.status = "enredado"
                self.status_timer = 3.0
            elif element == "fuego":
                self.status = "quemado"
                self.status_timer = 3.0
                self.burn_tick = 0.0
            elif element == "oscuridad":
                self.status = "maldito"
                self.status_timer = 3.5

        self.last_damage_taken = final_damage
        self.hp = max(0, self.hp - final_damage)
        self.trigger_hit_flash()
        return self.hp <= 0

    def apply_knockback(self, from_x: float, from_y: float, strength: float, wall_list: arcade.SpriteList):
        """Empuje físico suave que respeta los muros de la sala."""
        dx = self.center_x - from_x
        dy = self.center_y - from_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            return
        nx, ny = dx / dist, dy / dist
        orig_x, orig_y = self.center_x, self.center_y
        self.center_x += nx * strength
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_x = orig_x
        self.center_y += ny * strength
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_y = orig_y

    def chase_or_tactics(
        self,
        target_x: float,
        target_y: float,
        wall_list: arcade.SpriteList,
        enemy_projectiles: arcade.SpriteList = None,
        room=None,
    ):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)

        if dist == 0:
            self.change_x = 0
            self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)

        # Detectar si quedó frenado contra una estructura
        moved = math.hypot(self.center_x - self._last_pos[0], self.center_y - self._last_pos[1])
        self._last_pos = (self.center_x, self.center_y)
        if (abs(self.change_x) > 0.1 or abs(self.change_y) > 0.1) and moved < 0.25:
            self._stuck_timer += 1 / 60
        else:
            self._stuck_timer = max(0.0, self._stuck_timer - 1 / 30)

        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)

        # Si hay un pilar en medio (o se atascó), usar pathfinding BFS para rodearlo suavemente
        if room is not None and (not has_los or self._stuck_timer > 0.18):
            waypoint = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if waypoint is not None:
                wdx = waypoint[0] - self.center_x
                wdy = waypoint[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    return

        dir_x = dx / dist
        dir_y = dy / dist

        if self.enemy_type == "melee":
            self.change_x = dir_x * effective_speed
            self.change_y = dir_y * effective_speed

        elif self.enemy_type == "flanker":
            if dist < 130:
                tangent_x = -dir_y
                tangent_y = dir_x
                self.change_x = tangent_x * effective_speed * 1.3
                self.change_y = tangent_y * effective_speed * 1.3
            else:
                self.change_x = dir_x * effective_speed
                self.change_y = dir_y * effective_speed

        elif self.enemy_type == "ranged":
            if dist < 145:
                # Si al retroceder hay pared detrás, moverse lateralmente en lugar de atascarse
                rx, ry = -dir_x, -dir_y
                if room is not None and room._to_cell(self.center_x + rx * 28, self.center_y + ry * 28) in room.blocked_cells:
                    rx, ry = -dir_y, dir_x
                self.change_x = rx * effective_speed * 0.9
                self.change_y = ry * effective_speed * 0.9
            elif dist > 275:
                self.change_x = dir_x * effective_speed * 0.9
                self.change_y = dir_y * effective_speed * 0.9
            else:
                self.change_x = 0
                self.change_y = 0
                if self.shoot_cooldown <= 0 and enemy_projectiles is not None and has_los:
                    enemy_projectiles.append(
                        EnemyProjectile(
                            self.center_x,
                            self.center_y,
                            target_x,
                            target_y,
                            speed=self.proj_speed,
                            damage=self.proj_damage,
                            size=self.proj_size,
                        )
                    )
                    self.shoot_cooldown = self.shoot_interval
                    self.facing_right = target_x >= self.center_x
                    self.trigger_attack_animation(0.22)

    def draw_hp_bar(self):
        bar_width = 34
        bar_height = 5
        cx = self.center_x
        cy = self.top + 6

        arcade.draw_lbwh_rectangle_filled(
            cx - bar_width / 2,
            cy - bar_height / 2,
            bar_width,
            bar_height,
            arcade.color.DARK_GRAY,
        )

        filled = (self.hp / self.max_hp) * bar_width
        if filled > 0:
            arcade.draw_lbwh_rectangle_filled(
                cx - bar_width / 2,
                cy - bar_height / 2,
                filled,
                bar_height,
                arcade.color.RED,
            )

        status_text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if status_text:
            self.status_label.text = status_text
            self.status_label.x = cx
            self.status_label.y = cy + 9
            self.status_label.color = arcade.color.GOLD if self.reaction_timer > 0 else arcade.color.LIGHT_GRAY
            self.status_label.draw()
