"""
make_braga_sfx.py: sound files for the bandung_braga_crossing track script (assets/sfx_braga/).

    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/make_braga_sfx.py

Recorded (Wikimedia Commons, see CREDITS.txt; sources in data/braga_crossing/sfx_src/):
  crossing_bell.wav   Indonesian level-crossing sound (user file 2026-10-11, sfx_src/user_palang_pintu_indonesia.mp3), loopable.
  train_horn.wav      KAI CC203 horn (GE diesel, same family as CC206)
Synthesised here (no licence issues):
  train_rumble_loop.wav  wheel / rail rolling noise loop
  diesel_loop.wav        diesel engine drone loop (GE 7FDL-like firing harmonics)
  wheel_clack.wav        one wheel over a rail joint / crossing flangeway (thump + metallic click)
"""

import os
import wave

import aud
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "data", "braga_crossing", "sfx_src")
OUT = os.path.join(ROOT, "assets", "sfx_braga")
RATE = 44100


def load_mono(name):
    s = aud.Sound(os.path.join(SRC, name)).resample(RATE, False)
    d = s.data()
    return d.mean(axis=1) if d.ndim > 1 else d


def write(name, x, peak_db=-3.0):
    x = np.asarray(x, dtype=np.float64)
    x = x / max(np.abs(x).max(), 1e-9) * 10 ** (peak_db / 20)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(f"  {name}: {len(x) / RATE:.2f} s")


def loopable(x, fade_s):
    """Crossfade the tail into the head so the file loops without a click."""
    n = int(fade_s * RATE)
    head, body, tail = x[:n], x[n:-n] if n else x, x[-n:]
    t = np.linspace(0, 1, n)
    return np.concatenate([body, tail * (1 - t) + head * t])


def band_noise(n, lo, hi, rng):
    f = np.fft.rfftfreq(n, 1 / RATE)
    spec = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f)))
    spec *= ((f > lo) & (f < hi)) / np.maximum(f, 1.0) ** 0.5
    return np.fft.irfft(spec, n)                             # periodic over n samples -> loops cleanly


def main():
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(162)

    # 2026-10-11 user: real Indonesian crossing sound (user file, sfx_src/user_palang_pintu_indonesia.mp3, 30 s steady,
    # pattern period ~2.32 s): 4 periods from 5 s, normalised + soft-compressed, crossfaded into a seamless loop
    bell = load_mono("user_palang_pintu_indonesia.mp3")
    per = 2.32
    seg = bell[int(5.0 * RATE):int((5.0 + 4 * per + 0.2) * RATE)]
    seg = seg / np.max(np.abs(seg))
    seg = np.tanh(2.0 * seg) / np.tanh(2.0)
    write("crossing_bell.wav", loopable(seg, 0.2))

    horn = load_mono("CC203_Horn.wav")
    fade = np.ones(len(horn))
    fade[-int(0.2 * RATE):] = np.linspace(1, 0, int(0.2 * RATE))
    write("train_horn.wav", horn * fade)

    n = 8 * RATE                                              # rolling noise: low rumble + rail hiss, 8 s loop
    rumble = band_noise(n, 40, 400, rng) * 1.0 + band_noise(n, 400, 3000, rng) * 0.25
    t = np.arange(n) / RATE
    rumble *= 1 + 0.15 * np.sin(2 * np.pi * 0.5 * t)          # 0.5 Hz periodic -> loop-safe
    write("train_rumble_loop.wav", rumble, -6.0)

    n = 6 * RATE                                              # diesel: 13.333 Hz base (80 cycles in 6 s)
    t = np.arange(n) / RATE
    f0 = 40.0 / 3.0
    eng = np.zeros(n)
    for k in range(1, 40):
        amp = 1.0 / k ** 0.8 * (2.2 if k in (8, 16) else 1.0)  # firing order emphasis
        eng += amp * np.sin(2 * np.pi * f0 * k * t + rng.random() * 6.28)
    eng += 0.3 * band_noise(n, 80, 1200, rng) / max(np.abs(band_noise(n, 80, 1200, rng)).max(), 1e-9)
    eng += 0.05 * np.sin(2 * np.pi * 1800 * t)                 # faint turbo whine (1800 Hz: integer cycles)
    write("diesel_loop.wav", eng, -6.0)

    n = int(0.3 * RATE)
    t = np.arange(n) / RATE
    thump = np.sin(2 * np.pi * 75 * t) * np.exp(-t * 28)
    click = band_noise(n, 1800, 6000, rng)
    click = click / max(np.abs(click).max(), 1e-9) * np.exp(-t * 90)
    write("wheel_clack.wav", thump + 0.55 * click, -2.0)

    open(os.path.join(OUT, "CREDITS.txt"), "w", encoding="utf-8").write(
        "Sounds for the bandung_braga_crossing track script\n\n"
        "crossing_bell.wav - from 'Il segnale acustico di un passaggio a livello automatico.wav', Wikimedia Commons,\n"
        "  CC BY-SA 4.0, https://commons.wikimedia.org/wiki/File:Il_segnale_acustico_di_un_passaggio_a_livello_automatico.wav\n"
        "  (trimmed, made loopable). Italian automatic crossing bell, NOT a recording of JPL 162.\n"
        "train_horn.wav - from 'CC203 Horn.wav' by GETAS Productions, Wikimedia Commons, CC BY-SA 4.0,\n"
        "  https://commons.wikimedia.org/wiki/File:CC203_Horn.wav (mono, fade-out).\n"
        "train_rumble_loop.wav, diesel_loop.wav, wheel_clack.wav - synthesised by scripts/tools/make_braga_sfx.py.\n")


main()
