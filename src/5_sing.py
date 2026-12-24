"""Make the spoken lines sing.

For each syllable: measure how the mouth shapes the sound (the spectral envelope), throw the
speaking pitch away, stretch the vowel to the length of the note, and drive the same mouth with
a new larynx at the pitch in the score. Then add an organ and a stone room.

usage: python3 5_sing.py <spoken dir> <out.wav> <timing.json>
"""
import itertools, json, sys, wave
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from carol import AMEN, AMEN_TUNE, TUNE, WORDS, midi, notes, syllables

SR, HOP, NFFT = 22050, 110, 1024
FPS = SR / HOP
FREQS = np.arange(NFFT // 2 + 1) * SR / NFFT
PITCH = {"s": (120, 330), "a": (120, 330), "t": (55, 220), "b": (70, 220)}  # speaking ranges


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def smooth(x, n):
    w = np.hanning(n + 2)[1:-1]
    return np.convolve(np.pad(x, n // 2, mode="edge"), w / w.sum(), "valid")[:len(x)]


# ---- listening to the speech ----

def analyse(x, part):
    """Per 5 ms frame: log envelope, loudness (dB), how voiced it is (0..1)."""
    lo, hi = (int(SR / f) for f in PITCH[part][::-1])
    n = len(x) // HOP
    pad = np.pad(x, NFFT)
    envs, voiced = np.zeros((n, len(FREQS))), np.zeros(n)
    f0 = np.mean(PITCH[part])
    for i in range(n):
        s = pad[NFFT + i * HOP - NFFT // 2:][:NFFT]
        ac = np.fft.irfft(np.abs(np.fft.rfft(s * np.hanning(NFFT), 2 * NFFT)) ** 2)[:hi + 1]
        k = lo + int(np.argmax(ac[lo:]))
        voiced[i] = np.clip((ac[k] / (ac[0] + 1e-9) - .3) / .3, 0, 1)
        if voiced[i] > .5:
            f0 = SR / k
        size = int(min(NFFT, 3 * SR / f0)) // 2 * 2
        w = np.zeros(NFFT)
        w[(NFFT - size) // 2:(NFFT + size) // 2] = np.hanning(size)
        power = np.abs(np.fft.rfft(s * w / np.sqrt((w ** 2).sum()))) ** 2
        c = np.concatenate([[0], np.cumsum(power)])  # average over one harmonic's width, which hides the old pitch
        half = f0 / 2 / FREQS[1]
        at = np.arange(len(power)) + .5
        a, b = np.clip(at - half, 0, len(power)), np.clip(at + half, 0, len(power))
        grid = np.arange(len(c))
        envs[i] = .5 * np.log((np.interp(b, grid, c) - np.interp(a, grid, c)) / (b - a) + 1e-10)
    band = (FREQS > 200) & (FREQS < 4000)
    loud = smooth(10 * np.log10(np.exp(2 * envs[:, band]).mean(1)), 7)
    return envs, loud, smooth(voiced, 9)


def split_word(loud, voiced, a, b, k):
    """Cut frames a..b into k syllables at the quietest valleys between loud, voiced peaks."""
    if k == 1:
        return [(a, b)]
    best = None
    step = 1 if k == 2 else 2
    vowel = np.where(voiced > .5, loud, -200)
    for cuts in itertools.combinations(range(a + 12, b - 11, step), k - 1):
        edges = [a, *cuts, b]
        if min(np.diff(edges)) < 12:
            continue
        peaks = [vowel[p:q].max() for p, q in zip(edges, edges[1:])]
        if min(peaks) < max(peaks) - 14:
            continue
        score = sum(min(peaks[i], peaks[i + 1]) - loud[c] for i, c in enumerate(cuts))
        if best is None or score > best[0]:
            best = (score, edges)
    return list(zip(best[1], best[1][1:]))


def find_syllables(line, starts, loud, voiced, reference):
    """(start, vowel start, vowel end, end) in frames for each syllable of a spoken line."""
    counts = [w.count("·") + 1 for w in line.split()]
    end = int(np.nonzero(loud > loud.max() - 40)[0][-1]) + 1
    starts = [s // HOP for s in starts]
    if len(starts) < len(counts):  # an unmarked word ("to know"): join it to its neighbour
        ref = np.array(reference) / HOP * (starts[-1] / (reference[-1] / HOP))
        gone = min(range(1, len(counts)), key=lambda g: np.abs(np.delete(ref, g) - starts).sum())
        counts[gone - 1:gone + 1] = [counts[gone - 1] + counts[gone]]
    out = []
    for a, b, k in zip(starts, starts[1:] + [end], counts):
        for p, q in split_word(loud, voiced, a, b, k):
            peak = p + int(np.argmax(np.where(voiced[p:q] > .3, loud[p:q], -200)))
            u = v = peak
            while u > p and loud[u - 1] > loud[peak] - 7 and voiced[u - 1] > .3:
                u -= 1
            while v < q - 1 and loud[v + 1] > loud[peak] - 7 and voiced[v + 1] > .3:
                v += 1
            out.append((p, u, v + 1, q))
    return out


# ---- singing ----

def time_map(syls, onsets, end):
    """For every output frame, which frame of the speech to use. Vowels land on the beat."""
    n = int(end * FPS)
    src, own = np.zeros(n), np.full(n, -1)
    lead = [min(u - p, 34) for p, u, _, _ in syls]
    tail = [min(q - v, 36) for _, _, v, q in syls]
    for i, (p, u, v, q) in enumerate(syls):
        t0 = int(onsets[i] * FPS)
        t1 = int(onsets[i + 1] * FPS) - lead[i + 1] if i + 1 < len(syls) else n
        room = t1 - t0
        close = min(tail[i], int(room * .45))
        hold = room - close
        a = max(t0 - lead[i], 0)
        src[a:t0], own[a:t0] = np.linspace(u - (t0 - a), u, t0 - a, endpoint=False), i
        size = v - u
        if hold > size:  # glide in, linger just before the middle of the vowel, glide out
            x = [0, .3 * size, .3 * size + (hold - size), hold]
            y = [u, u + .3 * size, u + .42 * size, v]
        else:
            x, y = [0, hold], [u, v]
        src[t0:t0 + hold] = np.interp(np.arange(hold), x, y)
        src[t0 + hold:t1] = np.linspace(v, v + tail[i], max(t1 - t0 - hold, 0), endpoint=False)
        own[t0:t1] = i
    return src, own


def sing(job):
    """Render one singer on one line."""
    folder, part, i, line, pitches, onsets, end, seed = job
    rng = np.random.default_rng(seed)
    x = np.fromfile(f"{folder}/{part}{i:02d}.f32", "<f4")
    starts = [int(v) for v in open(f"{folder}/{part}{i:02d}.txt").read().split()[1:]]
    reference = [int(v) for v in open(f"{folder}/s{i:02d}.txt").read().split()[1:]]
    envs, loud, voiced = analyse(x, part)
    syls = find_syllables(line, starts, loud, voiced, reference)
    assert len(syls) == len(pitches), (line, part, len(syls))
    onsets = [t + rng.normal(0, .008) for t in onsets]
    src, own = time_map(syls, onsets, end)
    n = len(src)
    k = np.clip(src.astype(int), 0, len(envs) - 2)
    f = (src - k)[:, None]
    env = envs[k] * (1 - f) + envs[k + 1] * f
    voice = np.interp(src, np.arange(len(voiced)), voiced)
    # even out the spoken emphasis, and shape each phrase with a breath at both ends
    level = np.array([loud[u:v].max() for _, u, v, _ in syls])
    gain = smooth(np.where(own >= 0, -.8 * (level[own] - level.max()), 0), 15)
    fade = np.interp(np.arange(n), [0, n - .22 * FPS, n - 1], [1, 1, 0]) * (own >= 0)
    env = np.exp(env + (gain * np.log(10) / 20)[:, None]) * smooth(fade, 7)[:, None]

    return larynx(env, voice, melody(pitches, onsets, end, n, rng), rng)


def melody(pitches, onsets, end, n, rng):
    """The larynx's pitch in Hz, frame by frame: slides, vibrato and a little human drift."""
    t = np.arange(n) / FPS
    note = np.zeros(n)
    since = np.zeros(n)
    for s, p in zip(onsets, pitches):
        note[t >= s - .05], since[t >= s] = p, 0
        since = np.where(t >= s, t - s, since)
    note[t < onsets[0] - .05] = pitches[0]
    vibrato = np.clip((since - .3) / .4, 0, 1) * .17 * np.sin(2 * np.pi * (rng.uniform(5.1, 5.7) * t + rng.random()))
    drift = np.interp(t, np.arange(0, end + 1, .4), rng.normal(0, .05, len(np.arange(0, end + 1, .4))))
    return hz(smooth(note, 17) + vibrato + drift)


def larynx(env, voice, f0, rng):
    """Sound the envelope: harmonics of f0 where it is voiced, hiss where it isn't."""
    n = len(f0)
    total = n * HOP
    at, frame = np.arange(total), np.arange(n) * HOP
    f0s = np.interp(at, frame, f0)
    phase = 2 * np.pi * np.cumsum(f0s) / SR
    out = np.zeros(total)
    rows = np.arange(n)
    for h in range(1, int(9500 / f0.min()) + 1):
        b = np.minimum(h * f0 / FREQS[1], len(FREQS) - 2)
        j = b.astype(int)
        amp = (env[rows, j] * (1 - b + j) + env[rows, j + 1] * (b - j)) * np.sqrt(voice) * (h * f0 < 9500)
        out += np.interp(at, frame, amp * np.sqrt(f0)) * np.cos(h * phase + rng.uniform(0, 2 * np.pi))
    # breath and consonants
    hiss = env * np.sqrt(1 - voice[:, None] * np.where(FREQS > 4500, .93, 1))
    size = 4 * HOP
    noise = np.fft.rfft(rng.normal(0, 1, (n, size)) * np.hanning(size), NFFT) * hiss
    frames = np.fft.irfft(noise)[:, :size] * np.sqrt(SR / 2) * .62
    breath = np.zeros(total + NFFT)
    for r in range(4):  # overlap-add, four interleaved sets at a time
        part_frames = frames[r::4].ravel()
        breath[r * HOP:r * HOP + len(part_frames)] += part_frames
    out += np.roll(breath, -2 * HOP)[:total]
    return out


# ---- the room and the organ ----

def organ(chord, seconds, bright):
    n = int((seconds + .25) * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    stops = [(1, 1), (2, .5), (3, .14), (4, .22), (6, .05), (8, .06)] + ([(5, .08), (12, .05), (16, .03)] if bright else [])
    for m in chord:
        for ratio, a in stops:
            if hz(m) * ratio < 9000:
                out += a * np.sin(2 * np.pi * hz(m) * ratio * t + m * ratio) * (1 + .02 * np.sin(2 * np.pi * 4.8 * t))
    return out * np.minimum(1, t / .05) * np.minimum(1, (n / SR - t) / .25)


def room(x, pan, seconds=2.6):
    """Place a part left to right in a synthetic stone chapel."""
    n = len(x) + int(seconds * SR)
    size = 2 ** int(np.ceil(np.log2(n * 2)))
    rng = np.random.default_rng(1592)
    t = np.arange(int(seconds * SR)) / SR
    fr = np.fft.rfftfreq(size, 1 / SR)
    spec = np.fft.rfft(x, size)
    out = []
    for gain in (np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)):
        ir = np.fft.rfft(rng.normal(0, 1, len(t)) * np.exp(-6.9 * t / 2.3) * np.minimum(1, t / .015), size)
        ir *= 1 / (1 + (fr / 2600) ** 2) * (fr > 90) / np.sqrt(SR * .17)
        out.append(np.fft.irfft(spec * (gain + .4 * ir), size)[:n])
    return np.stack(out, 1)


# ---- the arrangement ----

VERSES = [  # tempo, who sings (part, whose notes, octave shift), organ loudness, organ bright
    (92, [("s", 0, 0)], .5, False),
    (92, [("s", 0, 0), ("a", 1, 0), ("t", 2, 0), ("b", 3, 0)], .45, False),
    (92, [("s", 0, 0), ("a", 1, 0)], .4, False),
    (86, [("s", 0, 0), ("a", 1, 0), ("t", 2, 0), ("b", 3, 0)], 0, False),
    (90, [("t", 0, -12), ("b", 3, 0)], .4, False),
    (84, [("s", 0, 0), ("a", 1, 0), ("t", 2, 0), ("b", 3, 0)], .75, True),
]
LEVEL = {"s": 1.0, "a": .72, "t": .85, "b": 1.0}
PAN = {"s": -.35, "a": .2, "t": .45, "b": -.1}


def arrange():
    """Lay everything out in time: a list of sung lines and a list of organ chords."""
    lines, chords, t = [], [], .3
    for beats, *c in TUNE[3]:  # the organ gives the last phrase as an introduction
        chords.append((t, beats * 60 / 92, [midi(x) for x in c], .6, False))
        t += beats * 60 / 92
    t += .25
    for v, (tempo, singers, loud, bright) in enumerate(VERSES):
        for p in range(4):
            line = WORDS[4 * v + p][0]
            beat = 60 / tempo * (1.12 if (v, p) == (5, 3) else 1)
            begin, onsets, score = t, [], []
            for beats, *c in notes(line, p):
                onsets.append(t)
                score.append([midi(x) for x in c])
                if loud:
                    chords.append((t, beats * beat, score[-1], loud, bright))
                t += beats * beat
            lines.append((4 * v + p, line, singers, onsets, score, begin, t))
        t += .45
    t += .3
    onsets, score = [], []
    for beats, *c in AMEN_TUNE:
        onsets.append(t)
        score.append([midi(x) for x in c])
        chords.append((t, beats * .8, score[-1], .6, False))
        t += beats * .8
    lines.append((24, AMEN[0], VERSES[1][1], onsets, score, onsets[0], t))
    return lines, chords, t


def perform(singer, folder, out_wav, out_json):
    """Render every part with the given singer, add the organ and the room, and save the sound and its timing."""
    lines, chords, total = arrange()
    jobs, places = [], []
    lead = .25  # room before the first beat for an opening consonant
    for i, line, singers, onsets, score, begin, end in lines:
        for part, row, shift in singers:
            for desk in range(2):  # two singers to a part
                jobs.append((folder, part, i, line, [c[row] + shift for c in score],
                             [o - begin + lead for o in onsets], end - begin + lead, 1000 * i + 10 * ord(part) + desk))
                places.append((part, begin - lead, desk))
    with ProcessPoolExecutor() as pool:
        sung = list(pool.map(singer, jobs, chunksize=2))
    size = int((total + .5) * SR)
    stems = {p: np.zeros(size) for p in "satb"}
    for (part, at, desk), x in zip(places, sung):
        a = int((at + .011 * desk) * SR)
        stems[part][a:a + len(x)] += x[:size - a]
    for p in stems:  # level the four voices against each other
        s = stems[p]
        stems[p] = s * LEVEL[p] / np.sqrt((s[np.abs(s) > 1e-4] ** 2).mean())
    pipe = np.zeros(size + SR)
    for t, d, c, loud, bright in chords:
        x = organ(c, d, bright) * loud
        pipe[int(t * SR):int(t * SR) + len(x)] += x
    pipe = pipe[:size] * .75
    np.savez_compressed(out_wav + ".stems.npz", organ=pipe.astype("f4"), **{p: s.astype("f4") for p, s in stems.items()})
    placed = {p: room(stems[p], PAN[p]) for p in stems}
    placed["o"] = room(pipe, 0)
    peak = np.abs(sum(placed.values())).max()
    for p, x in [("", sum(placed.values())), *placed.items()]:
        with wave.open(out_wav.replace(".wav", f"-{p}.wav" if p else ".wav"), "wb") as w:
            w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((x * .89 / peak * 32767).astype("<i2").tobytes())
    json.dump([dict(line=i, text=l, singers=[[p, r, s] for p, r, s in who], onsets=[round(o, 3) for o in on], score=sc, end=round(e, 3))
               for i, l, who, on, sc, _, e in lines], open(out_json, "w"))
    print(f"{len(jobs)} vocal takes, {size / SR:.1f} seconds")


if __name__ == "__main__":
    perform(sing, *sys.argv[1:4])
