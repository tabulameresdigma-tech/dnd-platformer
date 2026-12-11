import arcade


class CrushingWall(arcade.SpriteSolidColor):
    """Pared móvil que baja y mata instantáneamente al contacto."""
    def __init__(self, x: float, start_y: float, width: float, min_y: float, speed: float = 0.85):
        super().__init__(width=int(width), height=24, color=arcade.color.DARK_SLATE_BLUE)
        self.center_x = x
        self.start_y = start_y
        self.center_y = start_y
        self.min_y = min_y
        self.speed = speed
        self.going_down = True

    def update_trap(self, delta_time: float, wall_list: arcade.SpriteList):
        if self.going_down:
            self.center_y -= self.speed
            if self.center_y <= self.min_y:
                self.going_down = False
        else:
            # Regresa rápido arriba para reiniciar el ciclo
            self.center_y += self.speed * 2.5
            if self.center_y >= self.start_y:
                self.center_y = self.start_y
                self.going_down = True


class ArrowProjectile(arcade.SpriteSolidColor):
    """Flecha disparada por la caja lanzadora."""
    def __init__(self, x: float, y: float, dx: float, dy: float, speed: float = 6.5, damage: int = 20):
        super().__init__(width=10, height=22, color=arcade.color.CRIMSON)
        self.center_x = x
        self.center_y = y
        self.change_x = dx * speed
        self.change_y = dy * speed
        self.damage = damage

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class ArrowTrap(arcade.SpriteSolidColor):
    """Caja fija que dispara flechas en una sola dirección cada cierto tiempo."""
    def __init__(
        self,
        x: float,
        y: float,
        dx: float = 0,
        dy: float = -1,
        interval: float = 1.6,
        speed: float = 6.5,
        damage: int = 20,
    ):
        super().__init__(width=32, height=32, color=arcade.color.MAROON)
        self.center_x = x
        self.center_y = y
        self.dx = dx
        self.dy = dy
        self.interval = interval
        self.arrow_speed = speed
        self.arrow_damage = damage
        self.timer = interval * 0.5  # Dispara pronto al entrar

    def update_trap(self, delta_time: float, projectile_list: arcade.SpriteList):
        self.timer -= delta_time
        if self.timer <= 0:
            self.timer = self.interval
            offset_x = self.dx * 16
            offset_y = self.dy * 16
            arrow = ArrowProjectile(
                self.center_x + offset_x,
                self.center_y + offset_y,
                self.dx,
                self.dy,
                speed=self.arrow_speed,
                damage=self.arrow_damage,
            )
            projectile_list.append(arrow)


class BouncingFireball(arcade.SpriteSolidColor):
    """Bola de fuego (estrella) que rebota continuamente contra las paredes."""
    def __init__(self, x: float, y: float, vx: float = 3.2, vy: float = 2.8, size: int = 22, damage: int = 20):
        super().__init__(width=size, height=size, color=arcade.color.ORANGE)
        self.center_x = x
        self.center_y = y
        self.change_x = vx
        self.change_y = vy
        self.damage = damage

    def update_trap(self, delta_time: float, wall_list: arcade.SpriteList):
        # Mover y rebotar en X
        self.center_x += self.change_x
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_x -= self.change_x
            self.change_x *= -1

        # Mover y rebotar en Y
        self.center_y += self.change_y
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_y -= self.change_y
            self.change_y *= -1