import arcade
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, COLOR_FLOOR


class EndGameView(arcade.View):
    def __init__(self, victory: bool, stats: dict, team_config: list, controllers: list):
        super().__init__()
        self.victory = victory
        self.stats = stats
        self.team_config = team_config
        self.controllers = controllers

    def on_show_view(self):
        self.window.background_color = (20, 40, 30) if self.victory else (45, 18, 22)

    def on_draw(self):
        self.clear()
        title = "¡VICTORIA! MAZMORRA LIMPIA" if self.victory else "DERROTA - EL EQUIPO HA CAÍDO"
        color = arcade.color.GOLD if self.victory else arcade.color.RED_ORANGE

        arcade.draw_text(title, SCREEN_WIDTH / 2, SCREEN_HEIGHT - 120, color, 28, anchor_x="center", bold=True)

        # Resumen de la partida
        arcade.draw_text(
            f"Salas limpiadas: {self.stats['rooms_cleared']} / {self.stats['total_rooms']}",
            SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 + 30, arcade.color.WHITE, 18, anchor_x="center"
        )
        arcade.draw_text(
            f"Enemigos derrotados: {self.stats['enemies_defeated']}",
            SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 - 10, arcade.color.WHITE, 18, anchor_x="center"
        )

        # Opciones
        arcade.draw_text(
            "[ENTER] Reintentar con el mismo equipo",
            SCREEN_WIDTH / 2, 140, arcade.color.LIME_GREEN, 16, anchor_x="center", bold=True
        )
        arcade.draw_text(
            "[ESC] Volver a Selección de Personajes",
            SCREEN_WIDTH / 2, 95, arcade.color.LIGHT_GRAY, 14, anchor_x="center"
        )

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ENTER:
            from main import GameView
            game_view = GameView(self.team_config, self.controllers)
            game_view.setup()
            self.window.show_view(game_view)
        elif key == arcade.key.ESCAPE:
            from src.views.lobby_view import LobbyView
            self.window.show_view(LobbyView(self.controllers))