"""楽譜 (JSON) から、くり返せる対戦曲を作る。  compose.py <楽譜.json> <出力.wav>

{"bpm": 150, "tracks": [
  {"wave": "square", "volume": 40, "notes": "E4:.5 G4:.5 B4 -:1 E5:2"},     音名:長さ(拍)。長さを省くと1拍。- は休み。C4+E4+G4 で和音
  {"wave": "drums",  "volume": 70, "notes": "K:.5 H:.5 S:.5 H:.5", "times": 16}]}  K 低い太鼓、S 高い太鼓、H 金物
wave は square pulse saw triangle sine drums。times は並びをくり返す回数。長さは最も長いトラックに合わせ、短いトラックはくり返す。
"""
import json, re, sys, wave
import numpy as np
for stream in (sys.stdout, sys.stderr): stream.reconfigure(encoding="utf-8")
RATE = 44100
STEP = dict(zip("CDEFGAB", (0, 2, 4, 5, 7, 9, 11)))


def pitch(name):
    m = re.fullmatch(r"([A-G])([#b]?)(\d)", name)
    if not m: sys.exit(f"音名 {name} が読めません。C4, F#3, Bb5 のように書いてください")
    return 440 * 2 ** ((STEP[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]] + 12 * (int(m[3]) + 1) - 69) / 12)


def tone(kind, freq, size):
    t = np.arange(size) / RATE; p = t * freq % 1
    if kind == "sine": w = np.sin(2 * np.pi * p)
    elif kind == "triangle": w = 1 - 4 * abs(p - .5)
    else:  # 高い倍音を足しすぎないよう、倍音の和で作る
        w = np.zeros(size)
        for k in range(1, 25):
            if k * freq > 14000: break
            gain = {"saw": 1 / k, "square": (k % 2) / k, "pulse": np.sin(np.pi * k * .25) / k}[kind]
            if gain: w += gain * np.sin(2 * np.pi * k * freq * t)
    return w * np.minimum(1, np.arange(size) / 200) * (.35 + .65 * np.exp(-t * 4)) * np.minimum(1, (size - np.arange(size)) / 600)


def drum(kind, size, rng):
    t = np.arange(size) / RATE
    if kind == "K": return np.sin(2 * np.pi * (48 * t + 6 * (1 - np.exp(-t * 30)))) * np.exp(-t * 9) * 1.6
    noise = rng.uniform(-1, 1, size)
    if kind == "S": return (noise * .7 + np.sin(2 * np.pi * 190 * t) * .5) * np.exp(-t * 16)
    return np.diff(noise, prepend=0) * np.exp(-t * 55) * .5


def main(source, out):
    with open(source, encoding="utf-8-sig") as f: score = json.load(f)
    beat, rng, parts = 60 / score["bpm"], np.random.default_rng(1), []
    for track in score["tracks"]:
        notes, at = [], 0.0
        for word in track["notes"].replace("|", " ").split() * track.get("times", 1):
            name, _, long = word.partition(":"); long = float(long or 1); notes.append((at, long, name)); at += long
        parts.append((track, notes, at))
    beats = max(p[2] for p in parts); mixed = np.zeros((round(beats * beat * RATE), 2))
    if len(mixed) > RATE * 180: sys.exit("3分以内にしてください")
    for n, (track, notes, long) in enumerate(parts):
        pan = track.get("pan", 0) / 100; gain = track.get("volume", 50) / 250; start = 0.0
        while start < beats - 1e-6:
            for at, size, name in notes:
                if name == "-" or start + at >= beats: continue
                a = round((start + at) * beat * RATE); room = len(mixed) - a
                count = min(room, round(max(size, .5 if track["wave"] == "drums" else 0) * beat * RATE))
                w = sum(drum(x, count, rng) if track["wave"] == "drums" else tone(track["wave"], pitch(x), count) for x in name.split("+"))
                mixed[a:a + count, 0] += w * gain * (1 - max(0, pan)); mixed[a:a + count, 1] += w * gain * (1 + min(0, pan))
            start += long
    mixed = np.tanh(mixed * .9 / max(.3, np.percentile(abs(mixed), 99.5))) * .8
    with wave.open(out, "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(RATE); f.writeframes((mixed * 32767).astype("<i2").tobytes())
    print(f"できました: {out}  {len(mixed) / RATE:.1f}秒")


if __name__ == "__main__": main(*sys.argv[1:]) if len(sys.argv) == 3 else sys.exit(__doc__)
