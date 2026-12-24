"""Find every sentence in the manual that is, by accident, a line of iambic pentameter.

usage: python3 3_scan.py sentences.tsv sounds.json lines.tsv [feet]
"""
import json, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from ear import Ear
words_of = __import__("2_pronounce").words_of
ear = feet = None


def start(path, n):
    global ear, feet
    ear, feet = Ear(json.load(open(path))), n


def scan(item):
    text, page = item
    ws = words_of(text)
    if not ws or not 3 <= len(ws) <= 11 or len({w.lower() for w in ws}) < 3:
        return None
    r = ear.scan(ws, feet)
    return r and (r[0], r[1], r[2], ws[-1].lower(), page, text)


def main():
    first = {}
    for line in open(sys.argv[1]):
        page, text = line.rstrip("\n").split("\t")
        first.setdefault(text, page)
    with ProcessPoolExecutor(initializer=start, initargs=(sys.argv[2], int(sys.argv[4]) if len(sys.argv) > 4 else 5)) as pool:
        hits = sorted(filter(None, pool.map(scan, first.items(), chunksize=2000)))
    with open(sys.argv[3], "w") as out:
        for faults, *rest in hits:
            out.write("\t".join([f"{faults:.1f}", *map(str, rest)]) + "\n")
    print(len(first), "distinct sentences,", len(hits), "scan")
    print("by faults:", sorted(Counter(int(h[0]) for h in hits).items()))


if __name__ == "__main__":
    main()
