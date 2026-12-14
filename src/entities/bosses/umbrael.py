import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.boss import _notify_shield_block
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_UMBRAEL_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_eclipse_orb_texture() -> arcade.Texture:
    """Textura de orbe de eclipse (núcleo negro con corona dorada e halo índigo)."""
    key = "umbrael_eclipse_orb"
    if key in _UMBRAEL_TEX_CACHE:
        return _UMBRAEL_TEX_CACHE[key]

    img = Image.new("RGBA", (28, 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Halo índigo exterior
    d.ellipse((1, 1, 27, 27), fill=(72, 46, 138, 125))
    # Corona dorada de eclipse
    d.ellipse((4, 4, 24, 24), fill=(242, 198, 78, 245))
    # Núcleo sombrío desplazado ligeramente para efecto de eclipse lunar
    d.ellipse((6, 5, 22, 21), fill=(18, 12, 32, 255))
    # Destello mínimo en el borde
    d.ellipse((18, 17, 22, 21), fill=(255, 244, 196, 255))

    tex = arcade.Texture(name=key, image=img)
    _UMBRAEL_TEX_CACHE[key] = tex
    return tex


class EclipseOrb(arcade.Sprite):
    """Proyectil de sombra/eclipse lanzado por Umbrael y sus espejismos."""

    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float = 4.2, damage: int = 16):
        super().__init__(get_eclipse_orb_texture())
        self.center_x = x
        self.center_y = y
        self.damage = damage
        dx = target_x - x
        dy = target_y - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        self.angle = (self.angle + 220 * delta_time) % 360


class UmbraelBody(AnimatedSprite):
    """Cuerpo de Umbrael (original o copia ilusoria). Visualmente idénticos salvo pistas sutiles."""

    def __init__(
        self,
        stage: int,
        x: float,
        y: float,
        max_hp: int,
        is_real: bool = True,
        tell: str = "none",
    ):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=112,
            hitbox_size=80,
            fallback_color=(236, 194, 82),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.is_real = is_real
        self.tell = tell  # "none" (original), "no_shadow" (sin sombra), "flicker" (parpadeo distinto)
        self.has_shadow = (tell != "no_shadow")

        self.anchor_x = x
        self.anchor_y = y
        self.center_x = x
        self.center_y = y
        self.drift_phase = random.uniform(0.0, math.tau)
        self.drift_amp_x = 42.0 if is_real else 36.0
        self.drift_amp_y = 18.0

        self.max_hp = max_hp
        self.hp = max_hp
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        # Estado elemental
        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0

        # Pista sutil de parpadeo para la copia "flicker"
        self.flicker_clock = random.uniform(0.0, 0.5)
        self.is_flickering = False

        self.shoot_timer = random.uniform(1.0, 1.8)
        self.status_label = arcade.Text("", 0, 0, arcade.color.WHITE, 12, anchor_x="center", bold=True)

    def apply_element_hit(self, element: str, base_damage: int) -> bool:
        final_damage = base_damage
        self.last_reaction_triggered = ""
        if self.status == "enredado" and element == "fuego":
            final_damage += 30
            self.status = "quemado"
            self.status_timer = 3.0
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
            elif element == "oscuridad":
                self.status = "maldito"
                self.status_timer = 3.5

        self.last_damage_taken = final_damage
        self.hp = max(0, self.hp - final_damage)
        self.trigger_hit_flash()
        return self.hp <= 0

    def _show_reaction(self, text: str):
        self.reaction_text = text
        self.reaction_timer = 1.0

    def update_body(self, delta_time: float, is_split_mode: bool) -> bool:
        if self.reaction_timer > 0:
            self.reaction_timer -= delta_time
        if self.status_timer > 0:
            self.status_timer -= delta_time
            if self.status == "quemado":
                self.burn_tick += delta_time
                if self.burn_tick >= 0.5:
                    self.burn_tick = 0.0
                    self.hp = max(0, self.hp - 5)
                    if self.hp <= 0:
                        return True
            if self.status_timer <= 0:
                self.status = None

        # Deriva suave alrededor del punto de anclaje
        self.drift_phase += delta_time * (1.25 if is_split_mode else 1.55)
        amp_x = 34.0 if is_split_mode else 155.0
        amp_y = 18.0 if is_split_mode else 24.0
        target_x = max(110.0, min(SCREEN_WIDTH - 110.0, self.anchor_x + math.sin(self.drift_phase) * amp_x))
        target_y = max(135.0, min(SCREEN_HEIGHT - 115.0, self.anchor_y + math.cos(self.drift_phase * 1.4) * amp_y))
        self.change_x = (target_x - self.center_x) * min(1.0, delta_time * 4.5)
        self.change_y = (target_y - self.center_y) * min(1.0, delta_time * 4.5)
        self.center_x += self.change_x
        self.center_y += self.change_y

        # Pista sutil: la copia "flicker" parpadea con un ritmo diferente al original y a la copia sin sombra
        if self.tell == "flicker":
            self.flicker_clock += delta_time
            cycle = self.flicker_clock % 0.72
            if cycle < 0.14:
                self.alpha = 148
                self.is_flickering = True
            else:
                self.alpha = 255
                self.is_flickering = False
        else:
            self.alpha = 255
            self.is_flickering = False

        self.update_animation(delta_time)
        return False

    def draw_shadow(self):
        if not self.has_shadow:
            return
        sx = self.center_x
        sy = self.center_y - 46
        arcade.draw_ellipse_filled(sx, sy, 86, 24, (8, 5, 16, 170))
        arcade.draw_ellipse_outline(sx, sy, 88, 26, (58, 42, 102, 95), 1.5)

    def draw_hp_bar(self):
        """Barra de vida individual sobre cada cuerpo durante el Eclipse (visualmente idénticas)."""
        bar_w = 76
        bar_h = 7
        left = self.center_x - bar_w / 2
        bottom = self.top + 8
        ratio = max(0.0, min(1.0, self.hp / max(1, self.max_hp)))
        accent = tuple(self.boss_info["door_accent"])

        arcade.draw_lbwh_rectangle_filled(left - 2, bottom - 2, bar_w + 4, bar_h + 4, (14, 10, 22, 215))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
        if ratio > 0:
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, accent)
        arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, (240, 232, 255, 220), 1.2)

    def draw_status_overlay(self):
        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 18
            self.status_label.draw()


class UmbraelEncounter(BaseBossEncounter):
    """Stage 1 — Umbrael, el Eclipse de la Caverna (Alegoría de la Caverna: 3 copias con pistas sutiles)."""

    # Posiciones posibles bien espaciadas en la sala para las 3 copias
    SPLIT_SLOTS = [
        (215.0, SCREEN_HEIGHT - 145.0),
        (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT - 132.0),
        (SCREEN_WIDTH - 215.0, SCREEN_HEIGHT - 145.0),
        (240.0, 225.0),
        (SCREEN_WIDTH - 240.0, 225.0),
    ]

    def __init__(self, stage: int = 1, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        real_hp = max(1800, int(round(2000 * coop)))
        self.clone_base_hp = max(210, int(round(250 * coop)))
        self.orb_damage = max(15, int(round(18 * self.scaling["boss_damage_scale"])))
        self.shockwave_damage_one = max(46, int(round(48 * self.scaling["boss_damage_scale"])))
        self.shockwave_damage_two = max(74, int(round(78 * self.scaling["boss_damage_scale"])))
        self.orb_speed = min(6.0, 4.6 + 0.15 * (stage - 1))

        self.boss = UmbraelBody(
            stage=stage,
            x=SCREEN_WIDTH / 2.0,
            y=SCREEN_HEIGHT - 132.0,
            max_hp=real_hp,
            is_real=True,
            tell="none",
        )
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        self.clones: list[UmbraelBody] = []
        self.orb_list = arcade.SpriteList()

        # Máquina de estados: "solo" -> "splitting" -> "split" -> "reuniting" -> "solo"
        self.phase = "solo"
        self.split_duration = 14.0
        self.phase_timer = 4.5  # Primer eclipse rápido para presentar la prueba filosófica
        self.eclipse_flash = 0.0
        self.split_count = 0

        # Animación de la onda explosiva al reunirse las copias
        self.shockwave_timer = 0.0
        self.shockwave_duration = 0.65
        self.shockwave_origin = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0)

        accent = tuple(self.boss_info["door_accent"])
        self.boss_title_label = arcade.Text(
            f"STAGE {stage} — {self.boss_info['boss_title'].upper()}",
            SCREEN_WIDTH / 2,
            34,
            accent,
            11,
            anchor_x="center",
            bold=True,
        )
        self.phase_hint_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            56,
            (220, 205, 255),
            10,
            anchor_x="center",
            bold=True,
        )

    def _begin_split_transition(self, vfx=None):
        self.phase = "splitting"
        self.phase_timer = 0.65
        self.eclipse_flash = 0.7
        self.split_count += 1
        audio.play_sfx("special", volume=0.65)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (236, 194, 82), count=22, speed=195, size=14)
            vfx.add_shake(5.5, 0.25)
        self.banner_queue.append((
            "¡ECLIPSE DE LA CAVERNA! 3 formas surgen... ¡derrota al original antes de que se reúnan!",
            tuple(self.boss_info["door_accent"]),
        ))

    def _spawn_eclipse_triad(self, vfx=None):
        """Coloca al original y 2 copias idénticas con barras de vida independientes del mismo porcentaje visual."""
        if random.random() < 0.55:
            chosen = list(self.SPLIT_SLOTS[:3])
        else:
            chosen = [self.SPLIT_SLOTS[1], self.SPLIT_SLOTS[3], self.SPLIT_SLOTS[4]]
        random.shuffle(chosen)

        tells = ["none", "no_shadow", "flicker"]
        random.shuffle(tells)

        # Igualar el porcentaje visual inicial de las 3 barras de vida para que no delate cuál es el original
        real_ratio = max(0.15, min(1.0, self.boss.hp / max(1, self.boss.max_hp)))
        clone_cur_hp = max(85, int(round(self.clone_base_hp * real_ratio)))
        clone_max_hp = max(clone_cur_hp, int(round(clone_cur_hp / real_ratio)))

        self.clones.clear()
        self.boss_list = arcade.SpriteList()

        for (px, py), tell in zip(chosen, tells):
            if tell == "none":
                self.boss.anchor_x = px
                self.boss.anchor_y = py
                self.boss.center_x = px
                self.boss.center_y = py
                self.boss.shoot_timer = random.uniform(1.1, 1.8)
                self.boss_list.append(self.boss)
            else:
                clone = UmbraelBody(
                    stage=self.stage,
                    x=px,
                    y=py,
                    max_hp=clone_max_hp,
                    is_real=False,
                    tell=tell,
                )
                clone.hp = clone_cur_hp
                clone.shoot_timer = random.uniform(1.4, 2.3)
                self.clones.append(clone)
                self.boss_list.append(clone)

            if vfx:
                vfx.ring_burst(px, py, (110, 76, 190), count=14, speed=150, size=11)

        self.phase = "split"
        self.phase_timer = self.split_duration

    def _begin_reunion(self, vfx=None):
        """Si el tiempo termina con copias vivas, estas regresan al original para lanzar la onda explosiva."""
        if len(self.clones) == 0:
            self._finish_to_solo()
            return
        self.phase = "reuniting"
        self.phase_timer = 0.95
        audio.play_sfx("boss_ray", volume=0.55)
        if vfx:
            vfx.add_shake(4.5, 0.35)
        self.banner_queue.append((
            "¡LAS SOMBRAS REGRESAN AL ORIGINAL! ¡ONDA DE ECLIPSE INMINENTE!",
            arcade.color.ORANGE_RED,
        ))

    def _trigger_reunion_shockwave(self, players: arcade.SpriteList, vfx=None):
        """Al reunirse las copias con el original, estalla una onda expansiva que daña a todos en la sala."""
        ox, oy = self.boss.center_x, self.boss.center_y
        self.shockwave_origin = (ox, oy)
        self.shockwave_timer = self.shockwave_duration

        surviving_clones = len(self.clones)
        for clone in list(self.clones):
            clone.remove_from_sprite_lists()
        self.clones.clear()

        audio.play_sfx("explosion", volume=0.85)
        if vfx:
            vfx.ring_burst(ox, oy, (255, 110, 65), count=34, speed=280, size=18)
            vfx.ring_burst(ox, oy, (236, 194, 82), count=24, speed=210, size=14)
            vfx.add_shake(11.0, 0.4)

        # Daño global contundente a todos los jugadores vivos en la sala según cuántas copias sobrevivieron
        total_dmg = self.shockwave_damage_two if surviving_clones >= 2 else self.shockwave_damage_one
        for p in players:
            if not p.is_alive:
                continue
            dmg = p.take_damage(total_dmg, source="boss")
            if dmg > 0:
                audio.play_sfx("player_hit", volume=0.6)
                if vfx:
                    vfx.burst(p.center_x, p.center_y, (255, 115, 70), count=14, speed=150, size=12)
                    vfx.spawn_text(f"-{dmg} ¡ONDA ECLIPSE!", p.center_x, p.top + 14, arcade.color.RED_ORANGE, 13)
            elif p.was_last_hit_blocked:
                _notify_shield_block(p, vfx=vfx)

        self._finish_to_solo()

    def _finish_to_solo(self):
        self.clones.clear()
        self.boss_list = arcade.SpriteList()
        if self.boss.hp > 0:
            self.boss.anchor_x = SCREEN_WIDTH / 2.0
            self.boss.anchor_y = SCREEN_HEIGHT - 132.0
            self.boss_list.append(self.boss)
        self.phase = "solo"
        self.phase_timer = 6.0

    def _fire_from_body(self, body: UmbraelBody, players: arcade.SpriteList, vfx=None):
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        target = min(alive, key=lambda p: math.hypot(p.center_x - body.center_x, p.center_y - body.center_y))
        body.facing_right = target.center_x >= body.center_x
        body.trigger_attack_animation(0.22)

        dx = target.center_x - body.center_x
        dy = target.center_y - body.center_y
        base_ang = math.atan2(dy, dx)

        if self.phase == "solo":
            # En forma única dispara un abanico denso de 6 orbes de eclipse
            angles = (
                base_ang - 0.55,
                base_ang - 0.33,
                base_ang - 0.11,
                base_ang + 0.11,
                base_ang + 0.33,
                base_ang + 0.55,
            )
            dmg = self.orb_damage
            spd = self.orb_speed
        else:
            # Durante el eclipse cada una de las 3 formas dispara 3 proyectiles en abanico
            angles = (base_ang - 0.26, base_ang, base_ang + 0.26)
            dmg = max(13, int(round(self.orb_damage * 0.9)))
            spd = self.orb_speed * 0.94

        for ang in angles:
            tx = body.center_x + math.cos(ang) * 120.0
            ty = body.center_y + math.sin(ang) * 120.0
            self.orb_list.append(EclipseOrb(body.center_x, body.center_y, tx, ty, speed=spd, damage=dmg))

        if vfx:
            vfx.burst(body.center_x, body.center_y, (236, 194, 82), count=5, speed=85, size=8, lifetime=0.22)

    def _explode_fake_clone(self, clone: UmbraelBody, vfx=None):
        """Al destruir una copia falsa, esta se disipa en humo y libera un pequeño anillo de sombras."""
        cx, cy = clone.center_x, clone.center_y
        if clone in self.clones:
            self.clones.remove(clone)
        clone.remove_from_sprite_lists()

        audio.play_sfx("explosion", volume=0.55)
        if vfx:
            vfx.ring_burst(cx, cy, (148, 96, 235), count=20, speed=180, size=13)
            vfx.spawn_text("¡ESPEJISMO DESTRUIDO!", cx, cy + 28, (205, 160, 255), 13, lifetime=1.15)
            vfx.add_shake(4.0, 0.16)

        # Pequeña penalización esquivable: 6 orbes lentos en círculo
        for i in range(6):
            ang = (i / 6.0) * math.tau
            self.orb_list.append(
                EclipseOrb(
                    cx,
                    cy,
                    cx + math.cos(ang) * 100.0,
                    cy + math.sin(ang) * 100.0,
                    speed=2.85,
                    damage=max(10, int(round(self.orb_damage * 0.75))),
                )
            )

        # Si el jugador destruyó ambas copias falsas, evita la onda explosiva y queda solo el original
        if self.phase == "split" and len(self.clones) == 0:
            self.banner_queue.append((
                "¡Espejismos destruidos! Evitaste la Onda de Eclipse — ¡ataca al original!",
                arcade.color.GOLD,
            ))
            self._finish_to_solo()

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        if self.phase in ("splitting", "reuniting"):
            return False, 0, True

        target = hit_sprite if isinstance(hit_sprite, UmbraelBody) else self.boss
        if target is None or target not in self.boss_list:
            return False, 0, True

        died = target.apply_element_hit(element, base_damage)
        dealt = target.last_damage_taken

        if target.is_real:
            if died:
                # Al derrotar al original, todas las copias desaparecen al instante
                for clone in list(self.clones):
                    if vfx:
                        vfx.ring_burst(clone.center_x, clone.center_y, (236, 194, 82), count=14, speed=150, size=11)
                    clone.remove_from_sprite_lists()
                self.clones.clear()
                self.orb_list.clear()
            return died, dealt, False

        # Golpe a una copia falsa: baja su propia barra de vida hasta desvanecerse
        if died:
            self._explode_fake_clone(target, vfx=vfx)
        return False, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        if self.eclipse_flash > 0:
            self.eclipse_flash = max(0.0, self.eclipse_flash - delta_time)
        if self.shockwave_timer > 0:
            self.shockwave_timer = max(0.0, self.shockwave_timer - delta_time)

        self.phase_timer -= delta_time
        if self.phase == "solo":
            if self.phase_timer <= 0:
                self._begin_split_transition(vfx=vfx)
        elif self.phase == "splitting":
            if self.phase_timer <= 0:
                self._spawn_eclipse_triad(vfx=vfx)
        elif self.phase == "split":
            if self.phase_timer <= 0:
                self._begin_reunion(vfx=vfx)
        elif self.phase == "reuniting":
            # Atraer visualmente todas las copias vivas de regreso hacia el original
            for clone in self.clones:
                dx = self.boss.center_x - clone.center_x
                dy = self.boss.center_y - clone.center_y
                pull = min(1.0, delta_time * 6.5)
                clone.center_x += dx * pull
                clone.center_y += dy * pull
                clone.update_animation(delta_time)
            self.boss.update_animation(delta_time)
            if self.phase_timer <= 0:
                self._trigger_reunion_shockwave(players, vfx=vfx)

        # Actualizar cuerpos activos (original + copias si estamos en split)
        if self.phase in ("solo", "split"):
            is_split = (self.phase == "split")
            for body in list(self.boss_list):
                died_from_burn = body.update_body(delta_time, is_split_mode=is_split)
                if died_from_burn:
                    if body.is_real:
                        for c in list(self.clones):
                            c.remove_from_sprite_lists()
                        self.clones.clear()
                        self.orb_list.clear()
                        return
                    else:
                        self._explode_fake_clone(body, vfx=vfx)
                        continue

                body.shoot_timer -= delta_time
                if body.shoot_timer <= 0:
                    body.shoot_timer = random.uniform(1.35, 1.85) if not is_split else random.uniform(1.65, 2.35)
                    self._fire_from_body(body, players, vfx=vfx)

            # Daño por contacto directo con el jefe o copias
            for p in players:
                if not p.is_alive:
                    continue
                if arcade.check_for_collision_with_list(p, self.boss_list):
                    dmg = p.take_damage(self.orb_damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.5)
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, (180, 90, 255), count=8, speed=120)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)

        # Actualizar orbes de eclipse
        self.orb_list.update(delta_time)
        for orb in list(self.orb_list):
            out_of_bounds = (
                orb.center_x < 24 or orb.center_x > SCREEN_WIDTH - 24
                or orb.center_y < 24 or orb.center_y > SCREEN_HEIGHT - 24
            )
            if out_of_bounds or (wall_list is not None and arcade.check_for_collision_with_list(orb, wall_list)):
                orb.remove_from_sprite_lists()
                continue

            for p in players:
                if p.is_alive and arcade.check_for_collision(orb, p):
                    dmg = p.take_damage(orb.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.5)
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, (236, 194, 82), count=8, speed=120)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
                    orb.remove_from_sprite_lists()
                    break

    def draw(self):
        # Atmósfera sutil de eclipse durante la fase de multiplicación y reunión
        if self.phase == "split":
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (16, 10, 32, 48))
        elif self.phase == "reuniting":
            prog = 1.0 - max(0.0, self.phase_timer / 0.95)
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (120, 22, 36, int(35 + 65 * prog)))
            # Haces de energía mostrando a las copias regresando al original
            for clone in self.clones:
                arcade.draw_line(
                    clone.center_x,
                    clone.center_y,
                    self.boss.center_x,
                    self.boss.center_y,
                    (255, 130, 80, 210),
                    4,
                )
            arcade.draw_circle_outline(
                self.boss.center_x,
                self.boss.center_y,
                64 + 45 * (1.0 - prog),
                (255, 110, 65, 220),
                3.5,
            )
        elif self.eclipse_flash > 0:
            alpha = int(120 * (self.eclipse_flash / 0.7))
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (20, 12, 40, alpha))

        # Onda explosiva de Eclipse expandiéndose por toda la sala
        if self.shockwave_timer > 0:
            t = 1.0 - (self.shockwave_timer / self.shockwave_duration)
            ox, oy = self.shockwave_origin
            rad = 45.0 + t * 980.0
            a_fill = int(90 * (1.0 - t))
            a_ring = int(245 * (1.0 - t))
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 85, 45, a_fill))
            arcade.draw_circle_outline(ox, oy, rad, (255, 165, 70, a_ring), max(3.0, 18.0 * (1.0 - t)))
            arcade.draw_circle_outline(ox, oy, max(10.0, rad - 34.0), (236, 194, 82, a_ring), max(2.0, 8.0 * (1.0 - t)))

        # Dibujar sombras del suelo primero (la copia "no_shadow" NO proyecta sombra)
        if self.phase != "splitting":
            for body in self.boss_list:
                body.draw_shadow()

            # Dibujar cuerpos (la copia "flicker" parpadea con alpha reducido)
            self.boss_list.draw()

            # Barras de vida individuales sobre cada copia cuando está dividido + destello sutil de parpadeo
            for body in self.boss_list:
                if body.is_flickering:
                    arcade.draw_circle_outline(body.center_x, body.center_y, 50, (170, 145, 255, 80), 1.5)
                if self.phase == "split":
                    body.draw_hp_bar()
                body.draw_status_overlay()

        # Orbes de eclipse
        self.orb_list.draw()

        # Barra inferior: durante "split" oculta el HP real y muestra cuenta regresiva hasta la Onda Explosiva
        if not self.is_defeated:
            bar_w = 420
            bar_h = 15
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            accent = tuple(self.boss_info["door_accent"])

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 215))

            if self.phase in ("split", "reuniting"):
                t_ratio = max(0.0, min(1.0, self.phase_timer / self.split_duration)) if self.phase == "split" else 0.0
                arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, (42, 22, 58))
                if t_ratio > 0:
                    bar_col = arcade.color.ORANGE_RED if self.phase_timer <= 4.0 else (175, 110, 255)
                    arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * t_ratio, bar_h, bar_col)
                arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.ORANGE_RED if self.phase_timer <= 4.0 else accent, 2)
                self.boss_title_label.text = (
                    f"ECLIPSE ACTIVO — REUNIÓN Y ONDA EXPLOSIVA EN {max(0.0, self.phase_timer):.1f}s"
                    if self.phase == "split"
                    else "¡LAS SOMBRAS SE REÚNEN — IMPACTO INMINENTE!"
                )
                self.boss_title_label.color = arcade.color.ORANGE_RED if (self.phase == "reuniting" or self.phase_timer <= 4.0) else accent
                self.boss_title_label.draw()
                self.phase_hint_label.text = f"{len(self.boss_list)} formas activas — Cada una tiene su propia vida; halla al original"
                self.phase_hint_label.draw()
            else:
                ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
                arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
                arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, accent)
                arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
                self.boss_title_label.text = f"STAGE {self.stage} — {self.boss_info['boss_title'].upper()}"
                self.boss_title_label.color = accent
                self.boss_title_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "umbrael",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — {self.boss_info['boss_title'].upper()}",
            "col": list(self.boss_info["door_accent"]),
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "phase": self.phase,
            "pt": round(max(0.0, self.phase_timer), 1),
            "sdur": self.split_duration,
            "eflash": round(self.eclipse_flash, 2),
            "sw": round(self.shockwave_timer, 2),
            "swd": self.shockwave_duration,
            "swo": [round(self.shockwave_origin[0], 1), round(self.shockwave_origin[1], 1)],
            "ox": round(self.boss.center_x, 1),
            "oy": round(self.boss.center_y, 1),
            "bodies": [
                {
                    "x": round(b.center_x, 1),
                    "y": round(b.center_y, 1),
                    "fr": b.facing_right,
                    "a": int(b.alpha),
                    "sh": b.has_shadow,
                    "fl": b.is_flickering,
                    "hp": b.hp,
                    "mhp": b.max_hp,
                }
                for b in self.boss_list
            ] if self.phase != "splitting" else [],
            "orbs": [
                {"x": round(o.center_x, 1), "y": round(o.center_y, 1), "a": round(o.angle, 1)}
                for o in self.orb_list
            ],
        }
