import math
import arcade
from src.graphics.animation import AnimatedSprite


class NatureCompanion(AnimatedSprite):
    """Gato compañero de la Maga de Naturaleza que persigue y ataca enemigos cercanos."""

    def __init__(self, owner):
        super().__init__(
            sprite_dir="assets/sprites/companion/gato_naturaleza",
            display_size=38,
            hitbox_size=22,
            fallback_color=arcade.color.FOREST_GREEN,
        )
        self.owner = owner
        self.center_x = owner.center_x - 30
        self.center_y = owner.center_y - 30

        self.speed = 4.6
        self.damage = 12
        self.attack_cooldown = 0.75
        self.attack_timer = 0.0
        self.aggro_range = 240  # Distancia máxima a la que sale a atacar enemigos

    def _move_towards(self, target_x: float, target_y: float, stop_distance: float):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)

        if dist > stop_distance:
            self.change_x = (dx / dist) * self.speed
            self.change_y = (dy / dist) * self.speed
            self.center_x += self.change_x
            self.center_y += self.change_y
        else:
            self.change_x = 0
            self.change_y = 0

    def update_ai(self, delta_time: float, enemy_list: arcade.SpriteList, on_kill=None) -> bool:
        """
        Actualiza movimiento y ataque cuerpo a cuerpo.
        Devuelve True si derrotó a un enemigo en este frame.
        """
        if self.attack_timer > 0:
            self.attack_timer -= delta_time

        killed = False

        # Si el dueño cayó, el compañero se queda junto a él
        if not self.owner.is_alive:
            self._move_towards(self.owner.center_x, self.owner.center_y, stop_distance=35)
            self.update_animation(delta_time)
            return False

        # Buscar el enemigo más cercano al Mago de Naturaleza dentro del rango
        target_enemy = None
        min_dist = self.aggro_range
        for enemy in enemy_list:
            d = math.hypot(enemy.center_x - self.owner.center_x, enemy.center_y - self.owner.center_y)
            if d < min_dist:
                min_dist = d
                target_enemy = enemy

        if target_enemy:
            self._move_towards(target_enemy.center_x, target_enemy.center_y, stop_distance=22)

            dist_to_enemy = math.hypot(target_enemy.center_x - self.center_x, target_enemy.center_y - self.center_y)
            if dist_to_enemy <= 32 and self.attack_timer <= 0:
                self.attack_timer = self.attack_cooldown
                self.trigger_attack_animation(0.2)
                if target_enemy.apply_element_hit("naturaleza", self.damage):
                    if on_kill is not None:
                        on_kill(target_enemy)
                    else:
                        target_enemy.remove_from_sprite_lists()
                    killed = True
        else:
            self._move_towards(self.owner.center_x, self.owner.center_y, stop_distance=42)

        self.update_animation(delta_time)
        return killed
