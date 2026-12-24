"""Look up how each word sounds in the dictionary built into macOS.

usage: python3 2_pronounce.py sentences.tsv sounds.json
Only words from sentences short enough to be a line of verse are looked up.
"""
import json, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from ear import syllables, variants
from ctypes import CDLL, Structure, c_bool, c_char_p, c_long, c_uint32, c_void_p, create_string_buffer

UTF8 = 0x08000100
WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*$")
_cs = None


class Range(Structure):
    _fields_ = [("location", c_long), ("length", c_long)]


def define(word):
    global _cs
    if _cs is None:
        _cs = CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices")
        _cs.CFStringCreateWithCString.restype = _cs.DCSCopyTextDefinition.restype = c_void_p
        _cs.CFStringCreateWithCString.argtypes = [c_void_p, c_char_p, c_uint32]
        _cs.DCSCopyTextDefinition.argtypes = [c_void_p, c_void_p, Range]
        _cs.CFStringGetCString.argtypes = [c_void_p, c_char_p, c_long, c_uint32]
        _cs.CFStringGetCString.restype = c_bool
        _cs.CFRelease.argtypes = [c_void_p]
    s = _cs.CFStringCreateWithCString(None, word.encode(), UTF8)
    d = _cs.DCSCopyTextDefinition(None, s, Range(0, len(word)))
    _cs.CFRelease(s)
    if not d:
        return ""
    buf = create_string_buffer(400000)
    _cs.CFStringGetCString(d, buf, len(buf), UTF8)
    _cs.CFRelease(d)
    return buf.value.decode("utf8", "replace")


def sound(word):
    """(headword, [pronunciations], exact) for a word, or None.

    exact means the pronunciations are of the word itself; otherwise they are of
    the headword, and the ending still has to be added (file -> files)."""
    text = define(word)
    m = re.match(r"(\S+)", text)
    if not m:
        return None
    head = m[1].lower()
    if head != word:  # irregular forms are given inline: "children | \u02c8CHildr(\u0259)n |"
        own = re.search(r"\b%s \| ([^|]{1,40}) \|" % re.escape(word), text)
        if own and split_prons(own[1]):
            return head, split_prons(own[1]), True
    text = re.sub(r"\([^()]*\|[^()]*\)", "", text)  # "(past gave | ɡāv |)"
    text = re.split(r"\b(?:DERIVATIVES|PHRASES|PHRASAL VERBS|ORIGIN)\b", text)[0]
    prons = []
    for group in text.split("|")[1:]:
        for p in split_prons(group):
            # later groups may be other parts of speech (record), or derived words, or prose
            if not prons or (p not in prons and re.search("[^ -~]", p) and lengths(p) <= lengths(prons[0])):
                prons.append(p)
    return (head, prons[:5], head == word) if prons else None


def split_prons(group):
    return [p for p in re.split(r"[,;]\s*", group.strip()) if p and not re.search(r"[ .’-]", p)]


def lengths(p):
    """The syllable counts a pronunciation can have."""
    return {len(syllables(v)) for v in variants(p)}


def words_of(sentence):
    """The words of a sentence, or None if any token isn't a plain word."""
    out = []
    for tok in sentence.replace("—", " ").split():
        tok = tok.strip(".,;:!?\"'()“”‘’")
        if not WORD.match(tok):
            return None
        out.append(tok.replace("’", "'"))
    return out


def main():
    vocab = Counter()
    for line in open(sys.argv[1]):
        ws = words_of(line.rstrip("\n").split("\t")[1])
        if ws and 3 <= len(ws) <= 12:
            for w in ws:
                vocab.update(w.lower().split("-"))
    words = sorted(vocab)
    with ProcessPoolExecutor() as pool:
        found = dict(zip(words, pool.map(sound, words, chunksize=100)))
    found = {w: s for w, s in found.items() if s}
    json.dump(found, open(sys.argv[2], "w"), ensure_ascii=False)
    print(len(words), "words,", len(found), "in the dictionary")
    print("commonest missing:", [w for w, _ in vocab.most_common() if w not in found][:60])


if __name__ == "__main__":
    main()
