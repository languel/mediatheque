#!/usr/bin/env python3
"""Synthesize the Mediathèque's generated sound samples into inbox/ (WAV + a JSON sidecar each), ready for ingest.py.

Every sample is made from numbers here, with no recordings, and released under CC0. Loops are seamless: their
length is a whole number of beats or cycles, and anything that rings past the end wraps around to the start.
Use the item's original.wav for looping and sampling (the mp3 derivative adds a little silence at the start).

    .venv/bin/python tools/synth_samples.py          # write inbox/synth-*.wav and .json
    .venv/bin/python tools/ingest.py                  # then ingest, check and publish as usual
"""

from __future__ import annotations

import json
import wave
from datetime import date
from pathlib import Path

import numpy as np

SR = 44100
REPO_ROOT = Path(__file__).resolve().parent.parent
INBOX = REPO_ROOT / "inbox"
RNG = np.random.default_rng(1894)   # fixed seed: the same files every time


def t_axis(seconds: float) -> np.ndarray:
    return np.arange(int(round(seconds * SR))) / SR


def write_wav(path: Path, x: np.ndarray) -> None:
    """x: mono (n,) or stereo (n, 2), floats in -1..1, normalised to -1 dBFS peak."""
    x = np.asarray(x, dtype=np.float64)
    x = x / max(1e-9, np.max(np.abs(x))) * 10 ** (-1 / 20)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if pcm.ndim == 1 else 2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def one_pole_lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def svf_lowpass(x: np.ndarray, cutoff: np.ndarray | float, q: float = 0.7) -> np.ndarray:
    """A state-variable lowpass whose cutoff may change every sample."""
    cut = np.broadcast_to(np.asarray(cutoff, dtype=np.float64), x.shape)
    low = band = 0.0
    y = np.empty_like(x)
    damp = 1 / q
    for i, v in enumerate(x):
        f = 2 * np.sin(np.pi * min(cut[i], SR / 6) / SR)
        low += f * band
        high = v - low - damp * band
        band += f * high
        y[i] = low
    return y


# ─── test signals and noise ──────────────────────────────────────────────────────────────────────────────

def sine_sweep() -> np.ndarray:
    """10 s exponential sweep, 20 Hz to 20 kHz (the kind used to measure a room's impulse response)."""
    t = t_axis(10)
    f0, f1, T = 20.0, 20000.0, 10.0
    k = np.log(f1 / f0)
    phase = 2 * np.pi * f0 * T / k * (np.exp(t / T * k) - 1)
    fade = np.minimum(1, np.minimum(t / 0.01, (T - t) / 0.01))
    return np.sin(phase) * fade


def noise(color: str, seconds: float = 5.0) -> np.ndarray:
    n = int(seconds * SR)
    white = RNG.standard_normal(n)
    if color == "white":
        return white
    spec = np.fft.rfft(white)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    shape = 1 / np.sqrt(f) if color == "pink" else 1 / f   # pink: -3 dB/octave, brown: -6 dB/octave
    return np.fft.irfft(spec * shape, n)                   # periodic in n: loops seamlessly


# ─── a plucked string (Karplus–Strong) ───────────────────────────────────────────────────────────────────

def pluck(freq: float, seconds: float = 2.0, damping: float = 0.996, brightness: float = 0.5) -> np.ndarray:
    """A delay line one period long, fed back through a two-point average (the string's loss) and an allpass
    (the fraction of a sample the period does not fill), so the pitch is exact."""
    n = int(seconds * SR)
    period = SR / freq - 0.5          # the two-point average adds half a sample of delay
    size = int(period)
    frac = period - size
    if frac < 0.1:                    # keep the allpass delay in 0.1..1.1, where it is well behaved
        size -= 1
        frac += 1
    c = (1 - frac) / (1 + frac)
    line = one_pole_lowpass(RNG.uniform(-1, 1, size), 2000 + 10000 * brightness)
    out = np.zeros(n)
    prev = ap_x = ap_y = 0.0
    for i in range(n):
        y = line[i % size]
        out[i] = y
        avg = 0.5 * (y + prev)
        prev = y
        ap_y = c * avg + ap_x - c * ap_y
        ap_x = avg
        line[i % size] = damping * ap_y
    return out


MIDI = lambda m: 440.0 * 2 ** ((m - 69) / 12)


def pluck_scale() -> np.ndarray:
    """C major from C3 to C4, one note every 0.5 s."""
    notes = [48, 50, 52, 53, 55, 57, 59, 60]
    total = np.zeros(int((0.5 * len(notes) + 2.0) * SR))
    for i, m in enumerate(notes):
        p = pluck(MIDI(m), 2.0)
        s = int(i * 0.5 * SR)
        total[s:s + len(p)] += p
    return total


# ─── drums ───────────────────────────────────────────────────────────────────────────────────────────────

def kick(seconds: float = 0.6) -> np.ndarray:
    t = t_axis(seconds)
    f = 45 + 110 * np.exp(-t * 30)                        # pitch falls from 155 Hz to 45 Hz
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    click = RNG.standard_normal(len(t)) * np.exp(-t * 400) * 0.3
    return np.tanh(1.5 * (body + click))


def snare(seconds: float = 0.4) -> np.ndarray:
    t = t_axis(seconds)
    tone = (np.sin(2 * np.pi * 185 * t) + 0.5 * np.sin(2 * np.pi * 330 * t)) * np.exp(-t * 25)
    rattle = RNG.standard_normal(len(t))
    rattle = rattle - one_pole_lowpass(rattle, 1500)      # high-passed noise
    return 0.6 * tone + 0.8 * rattle * np.exp(-t * 14)


def hihat(seconds: float = 0.12) -> np.ndarray:
    t = t_axis(seconds)
    metal = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0))
    hiss = RNG.standard_normal(len(t))
    x = metal * 0.15 + hiss
    x = x - one_pole_lowpass(x, 7000)
    return x * np.exp(-t * 45)


def clap(seconds: float = 0.4) -> np.ndarray:
    t = t_axis(seconds)
    burst = RNG.standard_normal(len(t))
    burst = burst - one_pole_lowpass(burst, 900)
    env = np.zeros_like(t)
    for d in (0, 0.011, 0.022):                           # three quick claps, then the room
        env += np.where(t >= d, np.exp(-(t - d) * 180), 0)
    env += np.where(t >= 0.03, 0.5 * np.exp(-(t - 0.03) * 18), 0)
    return one_pole_lowpass(burst * env, 3500)


def drum_loop(bpm: float = 120.0, bars: int = 2) -> np.ndarray:
    """Two bars at 120 bpm (exactly 4 s), kick on 1 and 3, snare on 2 and 4, eighth-note hats; tails wrap around."""
    beat = 60 / bpm
    n = int(round(bars * 4 * beat * SR))
    out = np.zeros(n)

    def place(x: np.ndarray, at_beats: float, gain: float) -> None:
        s = int(round(at_beats * beat * SR))
        for i, v in enumerate(x):
            out[(s + i) % n] += gain * v                  # wrap: the loop has no seam

    k, sn, h = kick(), snare(), hihat()
    for b in range(bars * 4):
        if b % 2 == 0:
            place(k, b, 1.0)
        else:
            place(sn, b, 0.7)
        place(h, b, 0.25)
        place(h, b + 0.5, 0.18)
    place(k, bars * 4 - 0.5, 0.6)                         # a pickup kick into the next bar
    return out


# ─── tones ───────────────────────────────────────────────────────────────────────────────────────────────

def fm_bell(freq: float = MIDI(72), seconds: float = 4.0) -> np.ndarray:
    """Two-operator FM with an inharmonic ratio (1:1.4), the index decaying faster than the amplitude."""
    t = t_axis(seconds)
    index = 6 * np.exp(-t * 2.5)
    mod = np.sin(2 * np.pi * freq * 1.4 * t)
    return np.sin(2 * np.pi * freq * t + index * mod) * np.exp(-t * 1.2) * np.minimum(1, t / 0.002)


def drone_loop(seconds: float = 8.0) -> np.ndarray:
    """An A minor chord of detuned saws through a slowly opening lowpass; stereo, seamless at 8 s.

    Every frequency is a whole number of cycles in 8 s (a multiple of 1/8 Hz), the filter's sweep is one whole
    cycle, and the filter runs through the loop twice so its state at the end matches the start.
    """
    t = t_axis(seconds)
    q = 1 / seconds
    notes = [MIDI(45), MIDI(52), MIDI(57), MIDI(60), MIDI(64)]   # A2 E3 A3 C4 E4
    chans = []
    for side, detune in ((0, -1), (1, 1)):
        x = np.zeros_like(t)
        for f in notes:
            for d in (-1, 0, 1):
                ff = round((f * (1 + 0.003 * d * detune)) / q) * q
                x += 2 * ((ff * t + 0.37 * d) % 1) - 1   # sawtooth
        cutoff = 500 + 1500 * (0.5 - 0.5 * np.cos(2 * np.pi * t / seconds + side * 0.6))
        twice = svf_lowpass(np.concatenate([x, x]), np.concatenate([cutoff, cutoff]), q=1.2)
        chans.append(twice[len(x):])
    return np.stack(chans, axis=1)


def impulse_response(seconds: float = 2.5) -> np.ndarray:
    """A synthetic hall: decaying stereo noise that darkens as it fades, after a few early reflections."""
    t = t_axis(seconds)
    chans = []
    for side in range(2):
        x = RNG.standard_normal(len(t)) * np.exp(-t * 6.9 / seconds * 2.3)   # about -60 dB by the end
        x = svf_lowpass(x, 9000 * np.exp(-t * 1.4) + 800, q=0.7)
        for d, g in ((0.011, 0.6), (0.019, 0.45), (0.027, 0.35)):
            i = int((d + 0.002 * side) * SR)
            x[i] += g
        x[0] = 1.0
        chans.append(x)
    return np.stack(chans, axis=1)


# ─── the catalogue ───────────────────────────────────────────────────────────────────────────────────────

SAMPLES = [
    ("synth-sine-sweep", sine_sweep, "Sine sweep, 20 Hz to 20 kHz", "A 10-second exponential sine sweep across the range of hearing: a test signal, and the signal used to measure a room's impulse response.",
     ["sfx", "tonal", "mono", "generated", "short"], ["convolution", "audio-reactive", "sonification"], ["test signal", "sweep", "chirp"]),
    ("synth-white-noise", lambda: noise("white"), "White noise", "5 seconds of white noise: equal energy at every frequency. Loops seamlessly.",
     ["noise", "loop", "mono", "generated", "short"], ["audio-reactive", "convolution"], ["noise", "white noise"]),
    ("synth-pink-noise", lambda: noise("pink"), "Pink noise", "5 seconds of pink noise: equal energy in every octave, falling 3 dB per octave. Loops seamlessly.",
     ["noise", "loop", "mono", "generated", "short"], ["audio-reactive", "convolution"], ["noise", "pink noise"]),
    ("synth-brown-noise", lambda: noise("brown"), "Brown noise", "5 seconds of brown (red) noise: falling 6 dB per octave, a deep rumble. Loops seamlessly.",
     ["noise", "loop", "mono", "generated", "short", "drone"], ["audio-reactive"], ["noise", "brown noise", "red noise"]),
    ("synth-pluck-a3", lambda: pluck(MIDI(57), 2.5), "Plucked string, A3", "One Karplus–Strong plucked string at A3 (220 Hz), 2.5 s: a sampler root note.",
     ["one-shot", "tonal", "mono", "generated", "short"], ["granular", "midi"], ["Karplus-Strong", "pluck", "string", "A3"]),
    ("synth-pluck-scale", pluck_scale, "Plucked strings, C major scale", "Karplus–Strong plucked strings playing C major from C3 to C4, a note every half second.",
     ["music", "tonal", "mono", "generated", "short"], ["granular", "beat"], ["Karplus-Strong", "pluck", "scale", "C major"]),
    ("synth-kick", kick, "Kick drum", "A synthesized kick: a sine whose pitch falls from 155 Hz to 45 Hz, with a click. One-shot.",
     ["percussion", "one-shot", "mono", "generated", "short"], ["beat"], ["drum", "kick", "bass drum"]),
    ("synth-snare", snare, "Snare drum", "A synthesized snare: two tones and a burst of high-passed noise. One-shot.",
     ["percussion", "one-shot", "mono", "generated", "short"], ["beat"], ["drum", "snare"]),
    ("synth-hihat", hihat, "Closed hi-hat", "A synthesized closed hi-hat: six square waves at inharmonic frequencies and noise, high-passed, very short. One-shot.",
     ["percussion", "one-shot", "mono", "generated", "short"], ["beat"], ["drum", "hi-hat", "cymbal"]),
    ("synth-clap", clap, "Hand clap", "A synthesized clap: three quick bursts of band-limited noise and a short room. One-shot.",
     ["percussion", "one-shot", "mono", "generated", "short"], ["beat"], ["drum", "clap"]),
    ("synth-drum-loop-120", drum_loop, "Drum loop, 120 bpm", "Two bars at 120 bpm, exactly 4 seconds: kick on 1 and 3, snare on 2 and 4, eighth-note hats. Seamless.",
     ["percussion", "loop", "steady-beat", "tempo-mid", "mono", "generated", "short"], ["beat", "loop"], ["drum loop", "120 bpm", "4/4"]),
    ("synth-fm-bell", fm_bell, "FM bell, C5", "A two-operator FM bell at C5 (523 Hz), modulator at 1.4 times the carrier, the brightness fading faster than the sound. 4 s.",
     ["one-shot", "tonal", "mono", "generated", "short"], ["granular", "midi"], ["FM synthesis", "bell", "C5"]),
    ("synth-drone-loop", drone_loop, "Drone loop, A minor", "An A minor chord of detuned sawtooth waves through a slowly opening lowpass filter, stereo, 8 seconds. Seamless.",
     ["drone", "loop", "tonal", "stereo", "generated", "short"], ["loop", "granular", "audio-reactive"], ["drone", "pad", "A minor", "sawtooth"]),
    ("synth-impulse-response-hall", impulse_response, "Impulse response, synthetic hall", "A 2.5-second stereo impulse response of an imaginary hall (early reflections, then darkening noise): load it into a convolver for reverb.",
     ["impulse-response", "stereo", "generated", "short"], ["convolution"], ["impulse response", "reverb", "convolution"]),
]


def fade_tail(x: np.ndarray, seconds: float) -> np.ndarray:
    """A cosine fade over the last `seconds`, so a one-shot ends in silence instead of a click."""
    n = min(len(x), int(seconds * SR))
    ramp = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n))
    y = np.array(x, dtype=np.float64)
    y[-n:] = (y[-n:].T * ramp).T
    return y


def main() -> None:
    INBOX.mkdir(exist_ok=True)
    today = str(date.today())
    for slug, make, title, summary, tags, demos, keywords in SAMPLES:
        x = make()
        if "loop" not in tags and "impulse-response" not in tags:
            x = fade_tail(x, 0.6 if "pluck" in slug else 0.05)
        write_wav(INBOX / f"{slug}.wav", x)
        side = {
            "title": title,
            "date": today[:4],
            "summary": summary,
            "description": summary + " Made from numbers by tools/synth_samples.py (no recordings). For looping and sampling, use original.wav: the mp3 adds a little silence at the start.",
            "status": "review",
            "tags": tags,
            "keywords": keywords + ["synthesized"],
            "demos": demos,
            "collections": ["sound", "synth"],
            "creators": [{"name": "Mediathèque (tools/synth_samples.py)", "role": "synthesis"}],
            "source": {"archive": "Mediathèque", "url": "https://github.com/languel/mediatheque/blob/main/tools/synth_samples.py", "origin": "tools/synth_samples.py", "retrieved": today},
            "rights": {"status": "public-domain", "license": "CC0-1.0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                       "credit": f"{title}. Synthesized for Mediathèque, {today[:4]}. CC0.", "notes": "Made for this archive from code; dedicated to the public domain (CC0 1.0)."},
        }
        (INBOX / f"{slug}.json").write_text(json.dumps(side, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[synth] {slug}.wav")


if __name__ == "__main__":
    main()
