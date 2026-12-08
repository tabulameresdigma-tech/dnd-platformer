import math
import arcade


class EnemyProjectile(arcade.Sprite):
    """Proyectil mágico o flecha disparada por enemigos artilleros."""
    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float = 3.2, damage: int = 12):
        super().__init__()
        self.texture = arcade.make_soft_circle_texture(10, arcade.color.ORANGE_RED)
        self.center_x = x
        self.center_y = y
        self.damage = damage
        
        angle = math.atan2(target_y - y, target_x - x)
        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed

    def update(self, delta_time: float = 1/60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class Enemy(arcade.Sprite):
    """Enemigo con arquetipos tácticos: melee, flanker y ranged."""
    def __init__(self, x: float, y: float, enemy_type: str = "melee"):
        super().__init__()
        self.width = 36
        self.height = 36
        
        # Asignar color según el tipo de arquetipo táctico
        if enemy_type == "melee":
            self.color = arcade.color.CRIMSON
        elif enemy_type == "flanker":
            self.color = arcade.color.DARK_ORANGE
        else:  # ranged
            self.color = arcade.color.PURPLE

        self.texture = arcade.make_soft_square_texture(36, self.color)
        
        self.center_x = x
        self.center_y = y
        
        self.hp = 60
        self.max_hp = 60
        self.speed = 1.8
        self.enemy_type = enemy_type
        
        # Control de ataques a distancia para arquetipos 'ranged'
        self.shoot_cooldown = 0.0
        self.shoot_interval = 2.2

    def update_status(self, delta_time: float):
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= delta_time
        return self.hp <= 0

    def apply_element_hit(self, element: str, damage: int):
        self.hp -= damage
        return self.hp <= 0

    def chase_or_tactics(self, target_x: float, target_y: float, wall_list: arcade.SpriteList, enemy_projectiles: arcade.SpriteList = None):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)
        
        if dist == 0:
            return

        dir_x = dx / dist
        dir_y = dy / dist

        if self.enemy_type == "melee":
            self.change_x = dir_x * self.speed
            self.change_y = dir_y * self.speed

        elif self.enemy_type == "flanker":
            if dist < 130:
                tangent_x = -dir_y
                tangent_y = dir_x
                self.change_x = tangent_x * self.speed * 1.3
                self.change_y = tangent_y * self.speed * 1.3
            else:
                self.change_x = dir_x * self.speed
                self.change_y = dir_y * self.speed

        elif self.enemy_type == "ranged":
            if dist < 150:
                self.change_x = -dir_x * self.speed * 0.9
                self.change_y = -dir_y * self.speed * 0.9
            elif dist > 270:
                self.change_x = dir_x * self.speed * 0.9
                self.change_y = dir_y * self.speed * 0.9
            else:
                self.change_x = 0
                self.change_y = 0
                if self.shoot_cooldown <= 0 and enemy_projectiles is not None:
                    enemy_projectiles.append(EnemyProjectile(self.center_x, self.center_y, target_x, target_y))
                    self.shoot_cooldown = self.shoot_interval

        self.center_x += self.change_x
        self.center_y += self.change_y

    def draw_hp_bar(self):
        bar_width = 32
        bar_height = 5
        cx = self.center_x
        cy = self.center_y + 26
        
        # Barra de fondo gris oscuro
        arcade.draw_lbwh_rectangle_filled(
            cx - bar_width / 2, 
            cy - bar_height / 2, 
            bar_width, 
            bar_height, 
            arcade.color.DARK_GRAY
        )
        
        # Barra de vida actual roja
        filled = (self.hp / self.max_hp) * bar_width
        if filled > 0:
            arcade.draw_lbwh_rectangle_filled(
                cx - bar_width / 2, 
                cy - bar_height / 2, 
                filled, 
                bar_height, 
                arcade.color.RED
            )