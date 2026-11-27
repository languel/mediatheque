#!/usr/bin/env python3
"""Write the Mediathèque's basic Cardinal patches (Fundamental + Cardinal modules only) into inbox/, in the format
of the classroom FM starter (languel/cardinal-webmcp, patches/fm-filter-sequence.vcv). Then run ingest.py.

Port and parameter numbers were read from the live classroom rack (cardinal_inspect_module), so cables land on
the jacks named in the comments. Every cable is checked against those numbers before a file is written.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "inbox"

# inputs / outputs as confirmed in the classroom rack
PORTS = {
    "SEQ3": ({"tempo": 0, "clock": 1, "reset": 2, "steps": 3, "run": 4},
             {"trig": 0, "cv1": 1, "cv2": 2, "cv3": 3, "clock": 13}),
    "VCO": ({"pitch": 0, "fm": 1, "sync": 2, "pw": 3}, {"sin": 0, "tri": 1, "saw": 2, "sqr": 3}),
    "LFO": ({"fm": 0, "reset": 2, "pw": 3, "clock": 4}, {"sin": 0, "tri": 1, "saw": 2, "sqr": 3}),
    "VCF": ({"freq": 0, "res": 1, "drive": 2, "in": 3}, {"lpf": 0, "hpf": 1}),
    "ADSR": ({"attack": 0, "decay": 1, "sustain": 2, "release": 3, "gate": 4, "retrig": 5}, {"env": 0}),
    "VCA-1": ({"cv": 0, "in": 1}, {"out": 0}),
    "Noise": ({}, {"white": 0, "pink": 1, "red": 2, "violet": 3, "blue": 4, "gray": 5, "black": 6}),
    "VCMixer": ({"mixcv": 0, "ch1": 1, "ch2": 2, "ch3": 3, "ch4": 4}, {"mix": 0, "ch1": 1, "ch2": 2, "ch3": 3, "ch4": 4}),
    "Delay": ({"time": 0, "feedback": 1, "tone": 2, "mix": 3, "in": 4, "clock": 5}, {"mix": 0, "wet": 1}),
    "HostAudio2": ({"left": 0, "right": 1}, {}),
    "Scope": ({"ch1": 0, "ch2": 1, "trig": 2}, {}),
}
PLUGIN = {"HostAudio2": "Cardinal"}
WIDTH = {"SEQ3": 22, "VCO": 9, "LFO": 9, "VCF": 7, "ADSR": 9, "VCA-1": 3, "Noise": 3, "VCMixer": 10, "Delay": 8, "HostAudio2": 8, "Scope": 13}
COLOR = {"pitch": "#e2ba5f", "gate": "#f28671", "audio": "#74b5f4", "mod": "#90cc78", "fm": "#d877bc"}


class Patch:
    def __init__(self):
        self.modules, self.cables, self.x = [], [], 0

    def add(self, model, params=None, data=None, gap=1):
        mid = len(self.modules) + 1
        m = {"id": mid, "plugin": PLUGIN.get(model, "Fundamental"), "model": model, "version": "2.0",
             "params": [{"id": k, "value": v} for k, v in (params or {}).items()], "pos": [self.x, 0]}
        if data:
            m["data"] = data
        self.modules.append(m)
        self.x += WIDTH[model] + gap
        return mid

    def model(self, mid):
        return self.modules[mid - 1]["model"]

    def cable(self, src, out, dst, inp, kind="audio"):
        outs = PORTS[self.model(src)][1]
        ins = PORTS[self.model(dst)][0]
        assert out in outs, f"{self.model(src)} has no output {out}"
        assert inp in ins, f"{self.model(dst)} has no input {inp}"
        self.cables.append({"id": len(self.cables) + 1, "outputModuleId": src, "outputId": outs[out],
                            "inputModuleId": dst, "inputId": ins[inp], "color": COLOR[kind]})

    def write(self, name):
        doc = {"version": "2.4.1", "zoom": 0.82, "gridOffset": [-2, -0.12], "modules": self.modules, "cables": self.cables}
        ids = [m["id"] for m in self.modules]
        assert all(c["outputModuleId"] in ids and c["inputModuleId"] in ids for c in self.cables)
        (OUT / f"{name}.vcv").write_text(json.dumps(doc, indent=2) + "\n")
        print(name, len(self.modules), "modules", len(self.cables), "cables")


def seq3(cv1, gates, tempo=1.0):
    """SEQ3: tempo (log2 of steps a second: 1 is 2 steps a second, eighth notes at 120 bpm), 8 steps, row 1 of CVs (volts: 1 V an octave, 1/12 V a semitone)."""
    params = {0: tempo, 3: 8}
    params.update({4 + i: v for i, v in enumerate(cv1)})
    params.update({28 + i: g for i, g in enumerate(gates)})
    return params, {"running": True, "gates": gates, "clockPassthrough": True}


st = lambda n: n / 12   # semitones to volts

# 1. A subtractive bass line: saw → resonant lowpass, one envelope opening the filter and the amp.
p = Patch()
params, data = seq3([st(0), st(0), st(12), st(0), st(3), st(0), st(7), st(10)], [1, 1, 1, 1, 1, 0, 1, 1], tempo=1.0)
seq = p.add("SEQ3", params, data)
vco = p.add("VCO", {2: -24})                       # C2
vcf = p.add("VCF", {0: 0.32, 2: 0.72, 3: 0.55})    # cutoff, resonance, how far the envelope opens it
env = p.add("ADSR", {0: 0.0, 1: 0.34, 2: 0.12, 3: 0.25})
vca = p.add("VCA-1", {0: 0.9})
out = p.add("HostAudio2", {0: 0.3}, {"dcFilter": True})
scope = p.add("Scope")
p.cable(seq, "cv1", vco, "pitch", "pitch")
p.cable(seq, "trig", env, "gate", "gate")
p.cable(vco, "saw", vcf, "in")
p.cable(env, "env", vcf, "freq", "mod")
p.cable(vcf, "lpf", vca, "in")
p.cable(env, "env", vca, "cv", "gate")
p.cable(vca, "out", out, "left")
p.cable(vca, "out", out, "right")
p.cable(vca, "out", scope, "ch1")
p.write("subtractive-bassline")

# 2. Noise hi-hats: white noise → highpass → a short envelope; the sequencer sets the pattern and each step's brightness.
p = Patch()
params, data = seq3([st(0), st(-12), st(6), st(-12), st(0), st(-12), st(12), st(6)], [1, 1, 1, 0, 1, 1, 1, 1], tempo=2.0)   # sixteenths at 120 bpm
seq = p.add("SEQ3", params, data)
noise = p.add("Noise")
vcf = p.add("VCF", {0: 0.78, 2: 0.25, 3: 0.35})
env = p.add("ADSR", {0: 0.0, 1: 0.12, 2: 0.0, 3: 0.08})
vca = p.add("VCA-1", {0: 0.9})
out = p.add("HostAudio2", {0: 0.25}, {"dcFilter": True})
scope = p.add("Scope")
p.cable(noise, "white", vcf, "in")
p.cable(seq, "cv1", vcf, "freq", "pitch")
p.cable(seq, "trig", env, "gate", "gate")
p.cable(vcf, "hpf", vca, "in")
p.cable(env, "env", vca, "cv", "gate")
p.cable(vca, "out", out, "left")
p.cable(vca, "out", out, "right")
p.cable(vca, "out", scope, "ch1")
p.write("noise-hihats")

# 3. A detuned drone: three saws (two nearly in unison, one a fifth up) → mixer → lowpass swept by a slow LFO → delay.
p = Patch()
v1 = p.add("VCO", {2: -24})
v2 = p.add("VCO", {2: -23.85})
v3 = p.add("VCO", {2: -17.1})
mix = p.add("VCMixer", {0: 0.8, 1: 0.9, 2: 0.9, 3: 0.7})
lfo = p.add("LFO", {0: 0, 2: -3.0})               # bipolar, about 0.125 Hz
vcf = p.add("VCF", {0: 0.42, 2: 0.35, 3: 0.4})
dly = p.add("Delay", {1: 0.55, 2: 0.45, 3: 0.35})
out = p.add("HostAudio2", {0: 0.25}, {"dcFilter": True})
scope = p.add("Scope")
for i, v in enumerate((v1, v2, v3), 1):
    p.cable(v, "saw", mix, f"ch{i}")
p.cable(mix, "mix", vcf, "in")
p.cable(lfo, "sin", vcf, "freq", "mod")
p.cable(vcf, "lpf", dly, "in")
p.cable(dly, "mix", out, "left")
p.cable(dly, "mix", out, "right")
p.cable(dly, "mix", scope, "ch1")
p.write("detuned-drone")
