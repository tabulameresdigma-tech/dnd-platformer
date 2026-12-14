import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT


class EndGameView(arcade.View):
    def __init__(self, victory: bool, stats: dict, team_config: list, controllers: list, server=None):
        super().__init__()
        self.victory = victory
        self.stats = stats
        self.team_config = team_config
        self.controllers = controllers
        self.server = server

        title = "¡VICTORIA FINAL! LA TUMBA DE TABULA CONQUISTADA" if victory else "DERROTA — EL EQUIPO HA CAÍDO"
        color = arcade.color.GOLD if victory else arcade.color.RED_ORANGE

        self.title_text = arcade.Text(
            title,
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 95,
            color,
            24 if victory else 28,
            anchor_x="center",
            bold=True,
        )
        self.subtitle_text = arcade.Text(
            "Superaste las 7 pruebas cósmico-filosóficas y escribiste tu historia sobre la Singularidad Blanca."
            if victory
            else "Las sombras de la Tumba de Tabula prevalecieron esta vez... vuelve a intentarlo.",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 134,
            arcade.color.WHITE if victory else arcade.color.LIGHT_GRAY,
            12,
            anchor_x="center",
            italic=True,
        )

        stage = stats.get("stage", 1)
        chests_opened = stats.get("chests_opened", 0)
        total_chests = stats.get("total_chests", 0)
        gold_earned = stats.get("gold_earned", 0)

        self.rooms_text = arcade.Text(
            f"Nivel alcanzado en la Tumba de Tabula: {stage}   |   Salas limpiadas (piso): {stats['rooms_cleared']} / {stats['total_rooms']}",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT / 2 + 65,
            arcade.color.CYAN,
            16,
            anchor_x="center",
            bold=True,
        )
        self.enemies_text = arcade.Text(
            f"Enemigos derrotados: {stats['enemies_defeated']}",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT / 2 + 25,
            arcade.color.WHITE,
            17,
            anchor_x="center",
        )
        self.chests_text = arcade.Text(
            f"Cofres abiertos: {chests_opened} / {total_chests}   |   Oro ganado por jugador: {gold_earned}",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT / 2 - 15,
            arcade.color.GOLD,
            16,
            anchor_x="center",
        )
        self.retry_text = arcade.Text(
            "[ENTER] Reintentar con el mismo equipo",
            SCREEN_WIDTH / 2,
            135,
            arcade.color.LIME_GREEN,
            16,
            anchor_x="center",
            bold=True,
        )
        self.lobby_text = arcade.Text(
            "[ESC] Volver a Selección de Personajes",
            SCREEN_WIDTH / 2,
            92,
            arcade.color.LIGHT_GRAY,
            14,
            anchor_x="center",
        )

    def on_show_view(self):
        self.window.background_color = (20, 40, 30) if self.victory else (45, 18, 22)
        audio.stop_music()
        audio.play_sfx("victory" if self.victory else "defeat", volume=0.6)

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.subtitle_text.draw()
        self.rooms_text.draw()
        self.enemies_text.draw()
        self.chests_text.draw()
        self.retry_text.draw()
        self.lobby_text.draw()

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ENTER:
            from main import GameView
            game_view = GameView(self.team_config, self.controllers, server=self.server)
            game_view.setup()
            self.window.show_view(game_view)
        elif key == arcade.key.ESCAPE:
            if self.server:
                self.server.broadcast({"type": "return_lobby"})
            from src.views.lobby_view import LobbyView
            self.window.show_view(LobbyView(self.controllers, server=self.server))
