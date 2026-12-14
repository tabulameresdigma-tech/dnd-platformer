import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_intro, get_stage_boss_info


class StageSummaryView(arcade.View):
    """Resumen al cruzar la Puerta Grande tras el jefe, antes de descender al siguiente nivel."""

    def __init__(self, game_view, summary: dict):
        super().__init__()
        self.game_view = game_view
        self.summary = summary
        self.stage = summary["stage"]
        self.next_stage = self.stage + 1
        self.pad_cooldown = 0.35

        cur_info = get_stage_boss_info(self.stage)
        next_title, _ = get_stage_intro(self.next_stage)

        self.title_text = arcade.Text(
            f"¡STAGE {self.stage} COMPLETADO!",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 78,
            tuple(cur_info["door_accent"]),
            26,
            anchor_x="center",
            bold=True,
        )
        self.subtitle_text = arcade.Text(
            f"Prueba superada: {cur_info['boss_title']}  ·  {cur_info['philosophy']}",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 114,
            arcade.color.LIGHT_GRAY,
            11,
            anchor_x="center",
        )

        self.stats_lines = [
            arcade.Text(
                f"Salas limpiadas en el nivel: {summary['rooms_cleared']} / {summary['total_rooms']}",
                SCREEN_WIDTH / 2,
                SCREEN_HEIGHT - 175,
                arcade.color.WHITE,
                15,
                anchor_x="center",
            ),
            arcade.Text(
                f"Enemigos derrotados: {summary['stage_enemies']}  (Total partida: {summary['total_enemies']})",
                SCREEN_WIDTH / 2,
                SCREEN_HEIGHT - 208,
                arcade.color.WHITE,
                15,
                anchor_x="center",
            ),
            arcade.Text(
                f"Cofres abiertos: {summary['stage_chests']} / {summary['total_stage_chests']}   |   Oro ganado en el nivel: +{summary['stage_gold']}g",
                SCREEN_WIDTH / 2,
                SCREEN_HEIGHT - 241,
                arcade.color.GOLD,
                15,
                anchor_x="center",
            ),
        ]

        # Resumen de cada jugador (se conservan oro y mejoras + curación de descanso +35%)
        self.party_texts = []
        base_y = SCREEN_HEIGHT - 300
        for idx, p in enumerate(game_view.player_list):
            self.party_texts.append(
                arcade.Text(
                    f"P{p.player_id} ({p.element.upper()}): {p.hp}/{p.max_hp} HP  ·  DMG {p.damage}  ·  VEL {p.move_speed:.1f}  ·  Oro: {p.gold}g",
                    SCREEN_WIDTH / 2,
                    base_y - idx * 24,
                    p.spell_color,
                    12,
                    anchor_x="center",
                    bold=True,
                )
            )

        self.heal_note = arcade.Text(
            "Descanso entre pisos: el equipo recupera +35% HP y conserva todo su oro y mejoras.",
            SCREEN_WIDTH / 2,
            135,
            arcade.color.SPRING_GREEN,
            11,
            anchor_x="center",
        )
        self.next_preview = arcade.Text(
            f"Siguiente destino: {next_title}",
            SCREEN_WIDTH / 2,
            98,
            arcade.color.CYAN,
            13,
            anchor_x="center",
            bold=True,
        )
        self.continue_text = arcade.Text(
            f"[ENTER / Click / A] Descender al Nivel {self.next_stage}",
            SCREEN_WIDTH / 2,
            52,
            arcade.color.GOLD,
            16,
            anchor_x="center",
            bold=True,
        )

    def on_show_view(self):
        self.window.background_color = (20, 18, 34)
        audio.stop_music()
        audio.play_sfx("victory", volume=0.55)

    def _descend(self):
        self.game_view.advance_to_next_stage()
        self.window.show_view(self.game_view)

    def on_draw(self):
        self.clear()

        # Marco decorativo central
        arcade.draw_lbwh_rectangle_filled(90, 118, SCREEN_WIDTH - 180, SCREEN_HEIGHT - 255, (28, 24, 44, 225))
        arcade.draw_lbwh_rectangle_outline(90, 118, SCREEN_WIDTH - 180, SCREEN_HEIGHT - 255, arcade.color.GOLD, 2)

        self.title_text.draw()
        self.subtitle_text.draw()
        for line in self.stats_lines:
            line.draw()
        for pt in self.party_texts:
            pt.draw()
        self.heal_note.draw()
        self.next_preview.draw()
        self.continue_text.draw()

    def on_update(self, delta_time: float):
        if self.pad_cooldown > 0:
            self.pad_cooldown = max(0.0, self.pad_cooldown - delta_time)
            return
        for ctrl in self.game_view.controllers:
            if ctrl and getattr(ctrl, "a", False):
                self._descend()
                return

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.ENTER, arcade.key.SPACE):
            self._descend()

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self._descend()
