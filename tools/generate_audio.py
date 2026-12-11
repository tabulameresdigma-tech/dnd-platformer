"""Genera efectos de sonido (.wav) y música en bucle para Angel Dungeon en assets/audio/.

Uso:
  .venv/bin/python tools/generate_audio.py
"""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 22050
OUT_DIR = "assets/audio"


def _write_wav(filename: str, samples: list[float]):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            frames += struct.pack("<h", int(clamped * 32767))
        wf.writeframes(bytes(frames))


def _env(t: float, dur: float, attack: float = 0.008, release: float = 0.05) -> float:
    if t < attack:
        return t / max(1e-6, attack)
    if t > dur - release:
        return max(0.0, (dur - t) / max(1e-6, release))
    return 1.0


def _triangle(phase: float) -> float:
    p = (phase / (2 * math.pi)) % 1.0
    return 4.0 * abs(p - 0.5) - 1.0


def _square(phase: float, duty: float = 0.5) -> float:
    p = (phase / (2 * math.pi)) % 1.0
    return 1.0 if p < duty else -1.0


def gen_spell():
    dur = 0.16
    n = int(dur * SAMPLE_RATE)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 540 + 420 * (1.0 - t / dur)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        s = (0.6 * math.sin(phase) + 0.3 * _triangle(phase * 1.5)) * _env(t, dur, 0.005, 0.11)
        out.append(s * 0.45)
    _write_wav("spell.wav", out)


def gen_melee():
    dur = 0.14
    n = int(dur * SAMPLE_RATE)
    rng = random.Random(42)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 280 - 150 * (t / dur)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        noise = rng.uniform(-1, 1) * (1.0 - t / dur)
        s = (0.55 * noise + 0.45 * _triangle(phase)) * _env(t, dur, 0.004, 0.09)
        out.append(s * 0.55)
    _write_wav("melee.wav", out)


def gen_special():
    dur = 0.35
    n = int(dur * SAMPLE_RATE)
    out = []
    freqs = [330.0, 440.0, 659.25]
    phases = [0.0, 0.0, 0.0]
    for i in range(n):
        t = i / SAMPLE_RATE
        sweep = 1.0 + 0.35 * (t / dur)
        val = 0.0
        for idx, f in enumerate(freqs):
            phases[idx] += 2 * math.pi * (f * sweep) / SAMPLE_RATE
            val += math.sin(phases[idx]) + 0.3 * _triangle(phases[idx] * 2)
        out.append((val / len(freqs)) * _env(t, dur, 0.01, 0.18) * 0.45)
    _write_wav("special.wav", out)


def gen_heal():
    notes = [523.25, 659.25, 783.99, 1046.5]
    step = 0.08
    out = []
    for f in notes:
        n = int(step * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = (0.7 * math.sin(2 * math.pi * f * t) + 0.3 * _triangle(2 * math.pi * f * 2 * t))
            out.append(s * _env(t, step, 0.006, 0.05) * 0.4)
    _write_wav("heal.wav", out)


def gen_hit():
    dur = 0.10
    n = int(dur * SAMPLE_RATE)
    rng = random.Random(7)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 210 * (1.0 - 0.65 * (t / dur))
        phase += 2 * math.pi * freq / SAMPLE_RATE
        s = (0.7 * math.sin(phase) + 0.35 * rng.uniform(-1, 1)) * _env(t, dur, 0.002, 0.07)
        out.append(s * 0.55)
    _write_wav("hit.wav", out)


def gen_enemy_death():
    dur = 0.24
    n = int(dur * SAMPLE_RATE)
    rng = random.Random(99)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 320 * (1.0 - 0.72 * (t / dur))
        phase += 2 * math.pi * freq / SAMPLE_RATE
        s = (0.55 * _square(phase, 0.35) + 0.45 * rng.uniform(-1, 1) * (1.0 - t / dur))
        out.append(s * _env(t, dur, 0.005, 0.16) * 0.38)
    _write_wav("enemy_death.wav", out)


def gen_reaction():
    dur = 0.32
    n = int(dur * SAMPLE_RATE)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        f1 = 440 + 380 * (t / dur)
        f2 = 660 + 260 * (t / dur)
        s = 0.5 * math.sin(2 * math.pi * f1 * t) + 0.5 * _triangle(2 * math.pi * f2 * t)
        out.append(s * _env(t, dur, 0.005, 0.18) * 0.5)
    _write_wav("reaction.wav", out)


def gen_player_hit():
    dur = 0.18
    n = int(dur * SAMPLE_RATE)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 160 - 75 * (t / dur)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        s = (0.65 * _square(phase, 0.4) + 0.35 * math.sin(phase * 0.5)) * _env(t, dur, 0.003, 0.12)
        out.append(s * 0.45)
    _write_wav("player_hit.wav", out)


def gen_chest_open():
    notes = [523.25, 659.25, 783.99, 987.77, 1046.5]
    durs = [0.08, 0.08, 0.08, 0.09, 0.24]
    out = []
    for f, d in zip(notes, durs):
        n = int(d * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = 0.6 * math.sin(2 * math.pi * f * t) + 0.35 * _triangle(2 * math.pi * f * 2 * t)
            out.append(s * _env(t, d, 0.005, d * 0.6) * 0.45)
    _write_wav("chest_open.wav", out)


def gen_shop_buy():
    notes = [880.0, 1318.5]
    durs = [0.06, 0.14]
    out = []
    for f, d in zip(notes, durs):
        n = int(d * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * f * 2 * t)
            out.append(s * _env(t, d, 0.003, d * 0.7) * 0.4)
    _write_wav("shop_buy.wav", out)


def gen_door_unlock():
    notes = [293.66, 369.99, 440.0]
    durs = [0.09, 0.09, 0.16]
    out = []
    for f, d in zip(notes, durs):
        n = int(d * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = _triangle(2 * math.pi * f * t)
            out.append(s * _env(t, d, 0.008, d * 0.6) * 0.45)
    _write_wav("door_unlock.wav", out)


def gen_boss_ray():
    dur = 0.45
    n = int(dur * SAMPLE_RATE)
    rng = random.Random(13)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 120 + 60 * math.sin(t * 45)
        phase += 2 * math.pi * freq / SAMPLE_RATE
        s = 0.5 * _square(phase, 0.5) + 0.5 * rng.uniform(-1, 1) * (1.0 - 0.5 * t / dur)
        out.append(s * _env(t, dur, 0.01, 0.25) * 0.48)
    _write_wav("boss_ray.wav", out)


def gen_explosion():
    dur = 0.38
    n = int(dur * SAMPLE_RATE)
    rng = random.Random(77)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.uniform(-1, 1)
        lp = lp * 0.82 + raw * 0.18
        sub = math.sin(2 * math.pi * (95 - 50 * t / dur) * t)
        s = (0.65 * lp * 2.2 + 0.45 * sub) * _env(t, dur, 0.005, 0.28)
        out.append(s * 0.55)
    _write_wav("explosion.wav", out)


def gen_victory():
    notes = [523.25, 659.25, 783.99, 1046.5, 783.99, 1046.5]
    durs = [0.11, 0.11, 0.11, 0.22, 0.11, 0.35]
    out = []
    for f, d in zip(notes, durs):
        n = int(d * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = 0.6 * math.sin(2 * math.pi * f * t) + 0.3 * _triangle(2 * math.pi * f * 2 * t)
            out.append(s * _env(t, d, 0.006, d * 0.45) * 0.45)
    _write_wav("victory.wav", out)


def gen_defeat():
    notes = [392.0, 349.23, 329.63, 293.66]
    durs = [0.18, 0.18, 0.18, 0.42]
    out = []
    for f, d in zip(notes, durs):
        n = int(d * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            s = 0.7 * _triangle(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * f * 0.5 * t)
            out.append(s * _env(t, d, 0.01, d * 0.5) * 0.42)
    _write_wav("defeat.wav", out)


def gen_bgm_dungeon():
    """Bucle ambiental oscuro en Re menor (D minor) estilo RPG retro."""
    bpm = 100
    step = 60.0 / bpm / 2.0  # corcheas (0.3s)
    # Progresión: Dm - Bb - C - A7 (32 corcheas = 9.6s)
    arp = [
        293.66, 349.23, 440.00, 587.33, 440.00, 349.23, 440.00, 523.25,
        233.08, 293.66, 349.23, 466.16, 349.23, 293.66, 349.23, 440.00,
        261.63, 329.63, 392.00, 523.25, 392.00, 329.63, 392.00, 440.00,
        220.00, 277.18, 329.63, 440.00, 392.00, 329.63, 277.18, 329.63,
    ]
    bass = [146.83] * 8 + [116.54] * 8 + [130.81] * 8 + [110.00] * 8
    out = []
    for note, bfreq in zip(arp, bass):
        n = int(step * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            lead = _triangle(2 * math.pi * note * t) * _env(t, step, 0.012, step * 0.65)
            pad = math.sin(2 * math.pi * bfreq * t) * 0.55
            out.append((lead * 0.34 + pad * 0.28) * 0.45)
    _write_wav("bgm_dungeon.wav", out)


def gen_bgm_boss():
    """Bucle de batalla intenso en Re frigio/menor (144 BPM)."""
    bpm = 144
    step = 60.0 / bpm / 2.0
    riff = [
        293.66, 293.66, 440.00, 311.13, 293.66, 349.23, 311.13, 261.63,
        293.66, 293.66, 466.16, 440.00, 349.23, 311.13, 293.66, 220.00,
        233.08, 233.08, 349.23, 311.13, 293.66, 311.13, 349.23, 440.00,
        220.00, 277.18, 329.63, 440.00, 466.16, 440.00, 329.63, 277.18,
    ]
    bass = [146.83] * 16 + [116.54] * 8 + [110.00] * 8
    out = []
    for note, bfreq in zip(riff, bass):
        n = int(step * SAMPLE_RATE)
        for i in range(n):
            t = i / SAMPLE_RATE
            lead = (0.55 * _square(2 * math.pi * note * t, 0.25) + 0.45 * _triangle(2 * math.pi * note * t))
            lead *= _env(t, step, 0.006, step * 0.45)
            low = _triangle(2 * math.pi * bfreq * t) * _env(t, step, 0.005, step * 0.2)
            out.append((lead * 0.32 + low * 0.36) * 0.45)
    _write_wav("bgm_boss.wav", out)


def main():
    gen_spell()
    gen_melee()
    gen_special()
    gen_heal()
    gen_hit()
    gen_enemy_death()
    gen_reaction()
    gen_player_hit()
    gen_chest_open()
    gen_shop_buy()
    gen_door_unlock()
    gen_boss_ray()
    gen_explosion()
    gen_victory()
    gen_defeat()
    gen_bgm_dungeon()
    gen_bgm_boss()
    print(f"Generados {len(os.listdir(OUT_DIR))} archivos de audio en {OUT_DIR}/")


if __name__ == "__main__":
    main()
