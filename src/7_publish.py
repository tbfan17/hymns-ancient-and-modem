"""Build the public page in docs/, with a choir that owes nothing to Apple's voices.

The macOS licence doesn't allow recordings of its voices to be published. So here the same score is
sung on vowels alone, by mouths made from textbook formants.

usage: python3 7_publish.py <work folder>      (after 6_page.py)
"""
import base64, os, subprocess, sys
import numpy as np
from carol import AMEN, WORDS, syllables
voice = __import__("5_sing")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "https://github.com/tbfan17/hymns-ancient-and-modem"

# resonances of the mouth in Hz, for a tenor
FORMANTS = {
    "A": (700, 1150, 2600), "a": (740, 1600, 2500), "e": (540, 1750, 2500), "i": (300, 2200, 2900),
    "I": (400, 1950, 2550), "o": (450, 850, 2500), "O": (520, 880, 2600), "u": (330, 850, 2300),
    "U": (440, 1050, 2300), "V": (600, 1200, 2500), "r": (480, 1350, 1700),
}
SIZE = {"s": 1.17, "a": 1.12, "t": 1, "b": .94}  # shorter throats ring higher

VOWELS = """
iAAiuUAI eVoVVi aAViAVuA IUuari  VeIIoaIA IeoaIA IaueIIVuI VVIVrA  aUiVIVOe AVVerI aaVerVIe IUAIVI
VuIerrIe Iaieio VIuiiiuo oeOoVo  iuiAuVeer eVIVIi oUiUieVVI AouOVi  uIVOruUe Aueaue IaeVIOuo IiIOVe  Ae
""".split()
assert [len(v) for v in VOWELS] == [len(syllables(line)) for line, _ in WORDS + [AMEN]]


def ah(job):
    """Render one singer on the vowels of one line."""
    _, part, i, _, pitches, onsets, end, seed = job
    rng = np.random.default_rng(seed)
    onsets = [t + rng.normal(0, .008) for t in onsets]
    n = int(end * voice.FPS)
    t = np.arange(n) / voice.FPS
    f0 = voice.melody(pitches, onsets, end, n, rng)
    now = np.clip(np.searchsorted(onsets, t + .03, "right") - 1, 0, None)
    shape = np.array([(*FORMANTS[v], 3400, 4500) for v in VOWELS[i]])[now] * SIZE[part]
    shape = np.stack([voice.smooth(c, 15) for c in shape.T])
    shape[0] = np.maximum(shape[0], f0)  # singers open the mouth when the note climbs past the vowel
    env = 1 / (1 + voice.FREQS / 400) * np.ones((n, 1))
    for f, width in zip(shape[..., None], (80, 100, 130, 200, 260)):
        env = env * f ** 2 / np.sqrt((f ** 2 - voice.FREQS ** 2) ** 2 + (width * voice.FREQS) ** 2)
    band = (voice.FREQS > 200) & (voice.FREQS < 4000)
    env *= .03 / np.sqrt((env[:, band] ** 2).mean(1, keepdims=True))
    loud = np.interp(t, [onsets[0] - .06, onsets[0] + .06, end - .25, end - .01], [0, 1, 1, 0])
    for o in onsets[1:]:  # touch each new syllable
        loud *= 1 - .6 * np.exp(-((t - o + .02) / .03) ** 2)
    return voice.larynx(env * loud[:, None], np.full(n, .985), f0, rng)


CHANGES = [  # what the public page says differently
    ("sung by the voices of the Mac that keeps it.</p>",
     "set for four voices. The choir sings only the vowels. The consonants are up to you.</p>"),
    ("Choose a line to hear it sung.", "Choose a line to sing along with it."),
    ("['s','Samantha','soprano'],['a','Kathy','alto'],['t','Daniel','tenor'],['b','Fred','bass, since 1984']",
     "['s','Soprano',''],['a','Alto',''],['t','Tenor',''],['b','Bass','']"),
    ("So each voice speaks its lines, the shape of the mouth is measured two hundred times a second, and a new pitch is sung through it.</p>",
     "So in the full version each voice speaks its lines, the shape of the mouth is measured two hundred times a second, and a new pitch is sung through it.</p>"
     "<p>Apple’s licence keeps recordings of those voices off the web, so this page has a choir synthesised from nothing. "
     f"To hear the words, <a href=\"{REPO}\">build the carol on your own Mac</a>.</p>"),
]


def main():
    work = sys.argv[1]
    os.makedirs(work, exist_ok=True)
    os.makedirs(f"{HERE}/../docs", exist_ok=True)
    voice.perform(ah, None, f"{work}/carol.wav", f"{work}/timing.json")
    html = open(f"{HERE}/../index.html").read()
    cut = lambda a, b: a + html.split(a)[1].split(b)[0] + b
    changes = CHANGES + [(cut("  <figure>", "</figure>\n"), ""), (cut('<meta name="claude:search"', '">\n'),
        '<meta name="description" content="A Christmas carol in which every line was already in the Unix manual.">\n')]
    for old, new in changes:
        assert html.count(old) == 1, old
        html = html.replace(old, new)
    open(f"{HERE}/../docs/index.html", "w").write(html)
    with open(f"{HERE}/../docs/voices.js", "w") as f:
        f.write("// A synthetic choir and organ, as AAC audio. No recordings of Apple's voices.\nconst VOICES = {\n")
        for p in "satbo":
            subprocess.run(["afconvert", "-f", "m4af", "-d", "aac@44100", "-b", "64000", f"{work}/carol-{p}.wav", f"{work}/{p}.m4a"], check=True)
            f.write(f'"{p}": "{base64.b64encode(open(f"{work}/{p}.m4a", "rb").read()).decode()}",\n')
        f.write("};\n")


if __name__ == "__main__":
    main()
