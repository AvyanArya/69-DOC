"""Phase H: placeholder voiceover (local Piper TTS) + word timestamps (faster-whisper) +
HUSS HUSS HUSS shouts as separate clips (exact hit times) + synthesized impact + original
trap beat bed -> audio/vo.wav, hits.wav, beat.wav, mix.wav and timing.json.

A real audio/beat.wav you drop in (without beat.wav.generated next to it) is used as-is.
Manual overrides: timing.json "overrides": {"hits": [seconds, ...]}.
"""
import difflib
import json
import os
import re
import subprocess
import sys

import librosa
import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402

SR = 22050
VOICE = os.path.join(C.AUDIO, "voices", "en_US-ryan-high.onnx")
# (body text, number of HUSS shouts after it)
LINES = [
    ("In this town, everybody is at the water park... except me.", 3),
    ("They'll go to the water park for anything. A heatwave. A Wednesday.", 0),
    ("Once because a cloud looked a bit like a slide.", 0),
    ("While they're on the lazy river, I am in here building my lemonade empire.", 3),
    ("Four a.m. Squeeze three hundred lemons.", 3),
    ("Five a.m. Practise my handshake on a mannequin.", 3),
    ("Six a.m. Negotiate a sugar deal with my grandma. She drives a hard bargain.", 3),
    ("Noon. Grand opening. Not one customer.", 0),
    ("Then the water park closes... and four hundred thirsty people walk past my stand.", 0),
    ("Sold out in eleven minutes.", 3),
    ("Tomorrow I'm opening a towel stand.", 3),
]
GAP = 0.16
HUSS_LEAD = 0.22            # pause before the first HUSS
HUSS_SPACING = 0.34         # seconds between HUSS onsets
EXTRA_AFTER = {8: 1.0, 11: 1.4}
LEAD_IN = 0.25
BPM = 140


def tokens(text):
    return [t for t in re.findall(r"[A-Za-z0-9'.]+", text) if t.strip(".")]


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def tts(text, path, length=0.86):
    subprocess.run([os.path.join(os.path.dirname(sys.executable), "piper"), "-m", VOICE, "-f", path,
                    "--length-scale", str(length), "--sentence-silence", "0.12"],
                   input=text.encode(), check=True, capture_output=True)
    y, sr = sf.read(path, dtype="float32")
    assert sr == SR, sr
    return trim(y)


def trim(y, thr=0.01):
    idx = np.where(np.abs(y) > thr)[0]
    return y[max(0, idx[0] - 150): idx[-1] + 300] if len(idx) else y


def shout(y, drive=3.2):
    """Loud, hard, shouted: saturate + normalise near full scale."""
    y = np.tanh(drive * y / max(1e-6, np.max(np.abs(y))))
    return (y / np.max(np.abs(y)) * 0.98).astype(np.float32)


def hit_sound(sr=SR):
    """Punchy synthesized impact: pitch-dropping sine thump + noise snap + click."""
    t = np.arange(int(0.45 * sr)) / sr
    f = 140 * np.exp(-t * 9) + 45
    thump = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 7.5)
    rs = np.random.RandomState(1)
    snap = np.convolve(rs.normal(0, 1, len(t)) * np.exp(-t * 38), np.ones(3) / 3, "same")
    click = np.zeros_like(t); click[:40] = np.linspace(1, 0, 40)
    s = 0.9 * thump + 0.35 * snap + 0.4 * click
    return (s / np.max(np.abs(s))).astype(np.float32)


def make_beat(total, mute=(), sr=SR):
    """Original hard trap-style bed: 808 kick/bass, clap on 2 & 4, rolling hats. Mutes for `mute` ranges."""
    beat = 60.0 / BPM
    n = int(total * sr)
    out = np.zeros(n, np.float32)
    rs = np.random.RandomState(3)

    def add(sig, t, g=1.0):
        a = int(t * sr)
        if 0 <= a < n:
            out[a:a + len(sig)] += sig[:n - a] * g

    t = np.arange(int(0.6 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(55 + 120 * np.exp(-t * 30)) / sr) * np.exp(-t * 4.5)
    t2 = np.arange(int(0.25 * sr)) / sr
    clap = rs.normal(0, 1, len(t2)) * np.exp(-t2 * 22)
    clap = np.convolve(clap, [1, -0.8], "same") * 0.5
    t3 = np.arange(int(0.05 * sr)) / sr
    hat = np.convolve(rs.normal(0, 1, len(t3)), [1, -1], "same") * np.exp(-t3 * 90) * 0.25
    bass_notes = [43.65, 43.65, 51.91, 38.89]          # F1 F1 G#1 D#1 (808 line)
    bar = 4 * beat
    k = 0
    tt = 0.0
    while tt < total:
        b = int(tt / bar)
        for step in range(16):                       # 16th grid
            ts = tt + step * beat / 4
            if step in (0, 6, 10) or (b % 2 and step == 13):
                f0 = bass_notes[b % 4]
                tb = np.arange(int(0.55 * sr)) / sr
                bass = np.tanh(2.2 * np.sin(2 * np.pi * f0 * tb)) * np.exp(-tb * 3.2) * 0.55
                add(kick * 0.9 + np.pad(bass, (0, len(kick) - len(bass))), ts)
            if step in (4, 12):
                add(clap, ts, 0.7)
            roll = (b % 4 == 3 and step >= 12)
            if step % 2 == 0 or roll:
                add(hat, ts, 0.7 if step % 4 == 0 else 0.45)
            if roll:
                add(hat, ts + beat / 8, 0.4)
        tt += bar
    out /= max(1e-6, np.max(np.abs(out)))
    env = np.ones(n, np.float32)
    for a, b in mute:
        ia, ib = int(a * sr), int(b * sr)
        env[ia:ib] = 0.0
        env[max(0, ia - 300):ia] = np.linspace(1, 0, min(300, ia))
    return out * env

def word_times(model, y, text):
    """Whisper word timestamps aligned to the script tokens; char-length fallback."""
    script = tokens(text)
    dur = len(y) / SR
    y16 = librosa.resample(y, orig_sr=SR, target_sr=16000).astype(np.float32)
    segs, _ = model.transcribe(y16, word_timestamps=True, initial_prompt=text, language="en")
    ww = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]
    sm = difflib.SequenceMatcher(None, [norm(w) for w in script], [norm(w[0]) for w in ww])
    times = [None] * len(script)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            times[a + k] = (ww[b + k][1], ww[b + k][2])
    known = [k for k, t in enumerate(times) if t]
    if len(known) < len(script) * 0.5:          # bad transcription -> spread by length
        L = np.cumsum([0] + [len(w) + 1 for w in script]); L = L / L[-1] * dur
        return script, [(L[k], L[k + 1]) for k in range(len(script))]
    for k in range(len(script)):
        if times[k] is None:
            prev = max([j for j in known if j < k], default=None)
            nxt = min([j for j in known if j > k], default=None)
            t0 = times[prev][1] if prev is not None else 0.0
            t1 = times[nxt][0] if nxt is not None else dur
            run = [j for j in range(len(script)) if (prev is None or j > prev) and (nxt is None or j < nxt)]
            st = (t1 - t0) / len(run); i = run.index(k)
            times[k] = (t0 + i * st, t0 + (i + 1) * st)
    return script, times


def main():
    os.makedirs(os.path.join(C.AUDIO, "lines"), exist_ok=True)
    from faster_whisper import WhisperModel
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    huss = shout(tts("Huss!", os.path.join(C.AUDIO, "lines", "huss.wav"), length=0.8))

    vo = np.zeros(int(60 * SR), np.float32)
    cursor = LEAD_IN
    lines_out, hits = [], []

    def put(sig, t):
        a = int(t * SR)
        vo[a:a + len(sig)] += sig

    for i, (text, n_huss) in enumerate(LINES, 1):
        y = tts(text, os.path.join(C.AUDIO, "lines", f"L{i:02d}.wav"))
        y = shout(y, 1.6) * 0.8                 # a little punchier/louder overall
        script, times = word_times(model, y, text)
        start = cursor
        put(y, cursor)
        words = [dict(w=w, start=round(cursor + t[0], 3), end=round(cursor + t[1], 3)) for w, t in zip(script, times)]
        cursor += len(y) / SR
        if n_huss:
            cursor += HUSS_LEAD
            for k in range(n_huss):
                t = cursor + k * HUSS_SPACING
                put(huss, t)
                onset = t + 0.03
                words.append(dict(w="HUSS!", start=round(onset, 3), end=round(t + len(huss) / SR, 3), shout=True))
                hits.append(dict(time=round(onset, 3), line=i, n=k))
            cursor += (n_huss - 1) * HUSS_SPACING + len(huss) / SR
        for w in words:
            w["frame"] = int(round(w["start"] * C.FPS)) + 1
        lines_out.append(dict(id=i, text=text + (" " + " ".join(["HUSS!"] * n_huss) if n_huss else ""),
                              start=round(start, 3), end=round(cursor, 3), words=words))
        cursor += GAP + EXTRA_AFTER.get(i, 0.0)
        print(f"L{i:02d} " + " ".join(f"{w['w']}@{w['start']:.2f}" for w in words))

    total = cursor
    vo = vo[:int(total * SR)]
    prev = {}
    if os.path.exists(C.TIMING_JSON):
        prev = json.load(open(C.TIMING_JSON)).get("overrides", {})
    if prev.get("hits"):
        hits = [dict(time=t, line=None, n=None) for t in prev["hits"]]
    for h in hits:
        h["frame"] = int(round(h["time"] * C.FPS)) + 1
    sfx = np.zeros_like(vo)
    hs = hit_sound()
    for h in hits:
        a = int((h["time"] - 0.01) * SR)
        sfx[a:a + len(hs)] += hs[:len(sfx) - a]
    l8, l9 = lines_out[7], lines_out[8]
    mute = [(l8["start"] - 0.05, l9["start"] + 1.2)]          # beat drops out for "not one customer"
    beat_p = os.path.join(C.AUDIO, "beat.wav")
    generated = os.path.exists(beat_p + ".generated") or not os.path.exists(beat_p)
    if generated:
        sf.write(beat_p, make_beat(total, mute), SR)
        open(beat_p + ".generated", "w").write("synthesized by make_audio.py; delete beat.wav + this file to use your own")
    bed, bsr = sf.read(beat_p, dtype="float32")
    if bed.ndim > 1:
        bed = bed.mean(axis=1)
    if bsr != SR:
        bed = librosa.resample(bed, orig_sr=bsr, target_sr=SR)
    bed = np.pad(bed, (0, max(0, len(vo) - len(bed))))[:len(vo)]
    mix = vo + np.clip(sfx, -1, 1) * 0.6 + bed * 0.28
    mix = np.tanh(1.4 * mix) / np.tanh(1.4)                   # glue + loudness
    mix = mix / np.max(np.abs(mix)) * 0.97
    for nm, sig in (("vo", vo), ("hits", np.clip(sfx, -1, 1)), ("mix", mix)):
        sf.write(os.path.join(C.AUDIO, nm + ".wav"), sig, SR)
    timing = dict(fps=C.FPS, total=round(total, 3), total_frames=int(np.ceil(total * C.FPS)), lines=lines_out, hits=hits,
                  placeholder_vo=True, beat_generated=generated, overrides=prev or {"hits": []})
    json.dump(timing, open(C.TIMING_JSON, "w"), indent=1)
    print(f"TOTAL {total:.2f}s  {len(hits)} hits")


if __name__ == "__main__":
    main()
