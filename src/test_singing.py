"""Measure the finished parts: is each sung note at the pitch in the score?

usage: python3 test_singing.py <out.wav> <timing.json>
"""
import json, sys
import numpy as np
sing = __import__("5_sing")
SR = sing.SR


def pitch(x, near):
    """Fundamental near an expected frequency, by summing energy at its harmonics."""
    n = 2 ** 16
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))
    cents = np.arange(-300, 301, 4)
    power = [sum(spec[int(round(h * near * 2 ** (c / 1200) * n / SR))] for h in range(1, 9)) for c in cents]
    return cents[int(np.argmax(power))]


def main():
    stems, lines = np.load(sys.argv[1] + ".stems.npz"), json.load(open(sys.argv[2]))
    for part in "satb":
        off = []
        for l in lines:
            for p, row, shift in l["singers"]:
                if p == part:
                    ends = l["onsets"][1:] + [l["end"]]
                    for a, b, chord, word in zip(l["onsets"], ends, l["score"], sing.syllables(dict(enumerate([w for w, _ in sing.WORDS] + [sing.AMEN[0]]))[l["line"]])):
                        x = stems[part][int((a + .06) * SR):int((a + min(b - a, .6) * .7) * SR)]
                        off.append((pitch(x, sing.hz(chord[row] + shift)), l["line"], word))
        c = np.array([o[0] for o in off])
        wrong = [o for o in off if abs(o[0]) > 50]
        print(f"{part}: {len(c)} notes, median error {np.median(np.abs(c)):.0f} cents, {len(wrong)} more than a quarter-tone out", wrong[:8])
        assert len(wrong) <= len(c) * .03
        level = np.abs(stems[part])
        assert level.max() < 6 * np.sqrt((level[level > 1e-4] ** 2).mean()), "a spike in " + part


main()
