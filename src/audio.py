import os
import arcade
from src.paths import resource_path


class AudioManager:
    """Gestor centralizado de efectos de sonido y música en bucle con soporte de silencio (M)."""

    def __init__(self, audio_dir: str = "assets/audio"):
        self.audio_dir = audio_dir
        self.muted = False
        self._sounds: dict[str, arcade.Sound | None] = {}
        self._current_track: str | None = None
        self._music_player = None
        self._music_volume = 0.22

    def _load(self, name: str, streaming: bool = False) -> arcade.Sound | None:
        key = f"{name}:{'s' if streaming else 'm'}"
        if key in self._sounds:
            return self._sounds[key]

        for ext in (".wav", ".ogg", ".mp3"):
            path = resource_path(os.path.join(self.audio_dir, name + ext))
            if os.path.exists(path):
                try:
                    snd = arcade.load_sound(path, streaming=streaming)
                    self._sounds[key] = snd
                    return snd
                except Exception:
                    self._sounds[key] = None
                    return None

        self._sounds[key] = None
        return None

    def play_sfx(self, name: str, volume: float = 0.55):
        if self.muted:
            return
        snd = self._load(name, streaming=False)
        if snd is None:
            return
        try:
            arcade.play_sound(snd, volume=volume)
        except Exception:
            pass

    def play_music(self, track_name: str, volume: float = 0.22):
        self._music_volume = volume
        if self._current_track == track_name and self._music_player is not None:
            return
        self.stop_music()
        self._current_track = track_name
        if self.muted:
            return
        snd = self._load(track_name, streaming=False)
        if snd is None:
            return
        try:
            self._music_player = arcade.play_sound(snd, volume=volume, loop=True)
        except Exception:
            self._music_player = None

    def stop_music(self):
        if self._music_player is not None:
            try:
                arcade.stop_sound(self._music_player)
            except Exception:
                pass
            self._music_player = None

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted:
            self.stop_music()
        elif self._current_track:
            track = self._current_track
            self._current_track = None
            self.play_music(track, volume=self._music_volume)
        return self.muted


audio = AudioManager()
