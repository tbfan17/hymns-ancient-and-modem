"""Is every line really in the manual, does it fit the tune, and is the part-writing sound?

usage: python3 test_carol.py sentences.tsv
"""
import sys
from carol import AMEN_TUNE, TUNE, WORDS, midi, notes, plain, syllables

RANGES = [(60, 79), (55, 72), (48, 67), (41, 60)]  # soprano, alto, tenor, bass


def main():
    manual = {}
    for l in open(sys.argv[1]):
        page, text = l.rstrip("\n").split("\t")
        manual.setdefault(text, set()).add(page)
    for i, (line, page) in enumerate(WORDS):
        assert page in manual.get(plain(line), ()), (line, page)
        assert len(notes(line, i % 4)) == len(syllables(line)), line
    assert any("git commit --amen " in t for t in manual)
    chords = [[midi(n) for n in c[1:]] for phrase in TUNE + [AMEN_TUNE] for c in phrase]
    problems = []
    for i, c in enumerate(chords):
        for v, (lo, hi) in zip(c, RANGES):
            if not lo <= v <= hi:
                problems.append((i, "range", v))
        if not c[0] >= c[1] >= c[2] >= c[3]:
            problems.append((i, "voices cross", c))
        if i:
            p = chords[i - 1]
            for a in range(4):
                for b in range(a + 1, 4):
                    was, now = (p[a] - p[b]) % 12, (c[a] - c[b]) % 12
                    if was == now and now in (0, 7) and p[a] != c[a] and p[b] != c[b]:
                        problems.append((i, "parallel " + ("octaves" if now == 0 else "fifths"), "SATB"[a] + "SATB"[b]))
    assert not problems, problems
    print("24 lines verbatim in the manual; syllables fit;", len(chords), "chords with no parallels, crossings or range faults")


main()
