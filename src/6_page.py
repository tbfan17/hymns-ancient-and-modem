"""Build the page: index.html, voices.js and spectrogram.png in the folder above.

usage: python3 6_page.py sentences.tsv timing.json <folder with carol*.wav and .m4a> <spoken dir>
"""
import base64, json, os, struct, sys, zlib
import numpy as np
from carol import AMEN, TUNE, WORDS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
SR = 22050

COUPLETS = [
    ("This man page is bigger than the source file.", "comm(n)", "It hasn't been updated in a while.", "perlfaq3(1)"),
    ("In actual practice, simple scripts are rare.", "chat(8)", "Doing it only once will curl your hair.", "perlglossary(1)"),
    ("I get an error message when I try.", "Archive::Zip::FAQ(3pm)", "It's rather nicer than just calling \"die\"!", "Pod::Simple::Subclassing(3pm)"),
    ("No testing starts until a key is pressed.", "torque(1)", "But even this is dubious at best.", "perlfaq5(1)"),
    ("You will not notice this when using curl.", "curl(1)", "If I don't see that \"Perl:\", it's not from perl.", "perlfaq8(1)"),
    ("There is no magic to this, just do it.", None, "You don't, forget I even mentioned it.", "DBI(3pm)"),
]


def spectrogram(x, w=1400, h=380, top=5000, size=1024):
    pad = np.pad(x, size)
    at = np.linspace(size // 2, len(x) + size // 2, w).astype(int)
    s = np.abs(np.fft.rfft(np.stack([pad[a:a + size] for a in at]) * np.hanning(size), 2 * size))
    s = 20 * np.log10(s[:, np.linspace(top / SR * 2 * size - 1, 0, h).astype(int)].T + 1e-6)
    g = np.clip((s - s.max() + 62) / 62, 0, 1)[..., None]
    pine, green, snow = np.array([7, 42, 32]), np.array([52, 150, 108]), np.array([255, 255, 255])
    return np.where(g < .6, pine + (green - pine) * g / .6, green + (snow - green) * (g - .6) / .4)


def write_png(path, img):
    h, w, _ = img.shape
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    rows = b"".join(b"\0" + r.tobytes() for r in img.astype("u1"))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def main():
    sentences, timing, sound, spoken = sys.argv[1:5]
    manual = {}
    for l in open(sentences):
        page, text = l.rstrip("\n").split("\t")
        manual.setdefault(text, []).append(page)
    pairs = []
    for a, pa, b, pb in COUPLETS:
        pa = pa or manual[a][0]
        assert pa in manual[a] and pb in manual[b], (a, b)
        pairs.append((a, pa, b, pb))
    times = json.load(open(timing))
    lines = [dict(text=w, page=p, onsets=t["onsets"], end=t["end"]) for (w, p), t in zip(WORDS + [AMEN], times)]
    data = json.dumps(dict(lines=lines, tune=TUNE, pairs=pairs), ensure_ascii=False).replace("</", "<\\/")
    html = open(f"{HERE}/page.html").read()
    open(f"{OUT}/index.html", "w").write(html.replace("/*DATA*/null", data))
    voices = {p: base64.b64encode(open(f"{sound}/carol-{p}.m4a", "rb").read()).decode() for p in "satbo"}
    open(f"{OUT}/voices.js", "w").write("// The four singers and the organ, as AAC audio.\nconst VOICES = " + json.dumps(voices, indent=0) + ";\n")
    said = np.fromfile(f"{spoken}/s00.f32", "<f4")
    sung = np.load(f"{sound}/carol.wav.stems.npz")["s"][int((lines[0]["onsets"][0] - .25) * SR):int((lines[0]["end"] + .05) * SR)]
    write_png(f"{OUT}/spectrogram.png", np.concatenate([spectrogram(said), np.full((8, 1400, 3), 244), spectrogram(sung)]))


main()
