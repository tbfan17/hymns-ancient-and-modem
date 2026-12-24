"""An ear for iambic pentameter, built on the macOS dictionary's respellings."""
import itertools, re

VOWELS = "aäāâeēəiīoōôuûü\u035d\u035e"
VOWEL = r"o͞o|o͝o|oi|ou|[aäāâeēəiīoōôuûü]"
PHONE = re.compile(VOWEL + r"|NG|CH|SH|ZH|T͟H|TH|[ˈˌ]|[a-zɡ]")
IS_VOWEL = re.compile(f"(?:{VOWEL})$")
SIBILANT, VOICELESS = {"s", "z", "SH", "ZH", "CH", "j"}, {"p", "t", "k", "f", "TH", "s", "SH", "CH"}

# Little words that carry no stress of their own, so they can sit anywhere in a line.
WEAK = set("""a an the of to in on at by for from with as than or and nor but if so is are was were be been am has have
had do does did can could may might must shall should will would not no it its he she we you they them their his her our
your my me us i him that this these those there which who whom whose what when where how why while then else such some any
all each both one up out off into onto through via per till until since upon it's isn't aren't can't won't don't""".split())

# Words the dictionary lacks, files under another entry, or that have too many forms to parse.
EXTRA = {"must": ["məst"], "is": ["iz"], "are": ["är"], "was": ["wəz"], "were": ["wər"], "be": ["bē"], "been": ["bin"],
         "am": ["am"], "the": ["T͟Hə"], "a": ["ə"], "an": ["ən"], "of": ["əv"], "has": ["haz"], "have": ["hav"], "had": ["had"],
         "do": ["do͞o"], "does": ["dəz"], "did": ["did"], "can": ["kan"], "could": ["ko͝od"], "would": ["wo͝od"],
         "should": ["SHo͝od"], "will": ["wil"], "its": ["its"], "this": ["T͟His"], "these": ["T͟Hēz"], "those": ["T͟Hōz"],
         "as": ["az"], "at": ["at"], "i": ["ī"], "my": ["mī"], "so": ["sō"], "may": ["mā"], "but": ["bət"],
         "lives": ["līvz", "livz"], "isn't": ["ˈiznt"], "not": ["nät"], "config": ["ˈkänfig"], "init": ["iˈnit"], "stdin": ["ˌstandərdˈin"]}


def phones(p):
    return PHONE.findall(p)


def variants(p):
    """Expand optional sounds: ev(ə)rē -> everē, evrē. But pēp(ə)l is two syllables either way."""
    p = re.sub(rf"(?<=[^{VOWELS}])\(ə\)(?=[a-zɡ]([^{VOWELS}(ˈˌ]|$))", "ə", p)
    parts = re.split(r"\(([^)]*)\)", p)
    for keep in itertools.product([1, 0], repeat=len(parts) // 2):
        yield "".join(s if i % 2 == 0 else s * keep[i // 2] for i, s in enumerate(parts))


def syllables(p):
    """[(stress, sounds from this vowel to the next vowel)], stress 2 primary, 1 secondary, 0 none."""
    out, mark, ph = [], 0, phones(p)
    for i, x in enumerate(ph):
        nxt = next((y for y in ph[i + 1:] if y not in "ˈˌ"), "")
        syllabic = i and out and (x in "nl" and ph[i - 1] in "td" or x == "n" and ph[i - 1] == "z") and not IS_VOWEL.match(nxt)  # written, title, doesn't
        if x in "ˈˌ":
            mark = 2 if x == "ˈ" else 1
        elif IS_VOWEL.match(x) or syllabic:
            out.append([mark, ["ə", x] if syllabic else [x]])
            mark = 0
        elif out:
            out[-1][1].append(x)
    return out


def inflect(p, word, head):
    """Add a regular ending to a headword's pronunciation."""
    q = add_ending(p, word, head)
    return "ˈ" + q if q and "ˈ" not in q and len(syllables(q)) > 1 else q


def add_ending(p, word, head):
    last = phones(p)[-1] if phones(p) else ""
    stem = head[:-1] if head[-1] in "ey" else head
    if not word.startswith(stem):
        return None
    if re.search(r"(s|'s)$", word):
        return p + ("əz" if last in SIBILANT else "s" if last in VOICELESS else "z")
    if word.endswith("ed"):
        return p + ("əd" if last in "td" else "t" if last in VOICELESS else "d")
    for end, snd in (("ing", "iNG"), ("er", "ər"), ("est", "əst"), ("ly", "lē")):
        if word.endswith(end):
            return p + snd
    return None


class Ear:
    def __init__(self, sounds):
        self.sounds, self.cache = sounds, {}

    def raw(self, w):
        if w in EXTRA:
            return EXTRA[w]
        if w in self.sounds:
            head, prons, exact = self.sounds[w]
            return prons if exact else [q for q in (inflect(p, w, head) for p in prons) if q]
        for i in range(len(w) - 3, 2, -1):  # filename = file + name, stressed on the first half
            if w[:i] in self.sounds and w[i:] in self.sounds:
                a, b = self.raw(w[:i]), self.raw(w[i:])
                if a and b:
                    a = a[0] if "ˈ" in a[0] else "ˈ" + a[0]
                    return [a + "ˌ" + b[0].replace("ˈ", "").replace("ˌ", "")]
        return []

    def word(self, w):
        """Every way of saying a word, as tuples of syllables."""
        w = w.lower()
        if w not in self.cache:
            seen = []
            for parts in itertools.product(*[self.raw(x) for x in w.split("-")]):
                for v in variants("".join(parts)):
                    s = syllables(v)
                    if s and s not in seen:
                        seen.append(s)
            self.cache[w] = seen
        return self.cache[w]

    def scan(self, words, feet=5):
        """Best reading of the words as one iambic line: (faults, rhyme key, last stress), or None."""
        best = None
        states = [(0.0, 0, [], None)]  # faults, syllables so far, stresses, final syllables
        for i, w in enumerate(words):
            new = []
            for f, n, st, _ in states:
                for syl in self.word(w):
                    if n + len(syl) <= 2 * feet + 1:
                        c = [("w" if w.lower() in WEAK else "c") if len(syl) == 1 else s for s, _ in syl]
                        new.append((f, n + len(syl), st + c, (syl, w)))
            states = new
        for f, n, st, (syl, w) in states:
            f = faults(st, 2 * feet)
            if f is None or (best and f >= best[0]):
                continue
            tail = [x for _, x in syl]
            if n == 2 * feet + 1:
                if len(tail) < 2:
                    continue
                key, k = tail[-2:], -2
            else:
                key, k = tail[-1:], -1
            best = (f, " ".join(p for t in key for p in t), 2 if len(syl) == 1 else syl[k][0])
        return best


def faults(st, n):
    """Score stresses against x/x/x/... of n syllables (one extra unstressed is allowed). None = doesn't scan."""
    if len(st) not in (n, n + 1) or (len(st) == n + 1 and st[n] != 0):
        return None
    f = 0.0
    if st[0] == 2 and st[1] == 0:  # opening trochee: "Warnings are ..."
        f, st = 1.0, [0, 2] + st[2:]
    for i, s in enumerate(st[:n]):
        if i % 2 == 1:
            f += {"w": 0.7, 0: 0.5}.get(s, 0)
        elif s == 2:
            return None
        elif s == 1:
            f += 1
        elif s == "c":  # a stressed little word off the beat is only comfortable beside another stress
            f += 0.7 if any(0 <= j < n and st[j] in ("c", 2) for j in (i - 1, i + 1)) else 2
    return f
