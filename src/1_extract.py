"""Read every man page that ships with macOS and Xcode; write out its sentences.

usage: python3 1_extract.py sentences.tsv
"""
import hashlib, html, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser

DEV = "/Applications/Xcode.app/Contents/Developer"
ROOTS = ["/usr/share/man", f"{DEV}/usr/share/man",
         f"{DEV}/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk/usr/share/man",
         f"{DEV}/Toolchains/XcodeDefault.xctoolchain/usr/share/man"]
SKIP = ("SYNOPSIS", "SEE ALSO", "AUTHOR", "COPYRIGHT", "LIBRARY")
INLINE = {"a", "b", "i", "code", "em", "span", "var", "strong", "small", "cite", "q", "tt", "u", "sup", "sub", "mark"}


class Blocks(HTMLParser):
    """Collect the text of each block element, skipping code and dull sections."""
    def __init__(self):
        super().__init__()
        self.out, self.buf, self.pre, self.head, self.section = [], [], 0, False, ""

    def flush(self):
        text = " ".join("".join(self.buf).split())
        self.buf = []
        if self.head:
            self.section = text.upper()
        elif text and not self.section.startswith(SKIP):
            self.out.append(text)

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.buf.append(" ")
        elif tag not in INLINE:
            self.flush()
            self.head = tag in ("h1", "h2")
            self.pre += tag == "pre"

    def handle_endtag(self, tag):
        if tag not in INLINE:
            self.flush()
            if tag in ("h1", "h2"):
                self.head = False
            if tag == "pre":
                self.pre -= 1

    def handle_data(self, data):
        if not self.pre:
            self.buf.append(data)


def sentences(path):
    return list(split(path))


def split(path):
    page = subprocess.run(["mandoc", "-T", "html", "-O", "fragment", path], capture_output=True).stdout
    p = Blocks()
    p.feed(page.decode("utf8", "replace"))
    p.flush()
    for block in p.out:
        yield from re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", block)


def main():
    files, seen = [], set()
    for root in ROOTS:
        for d, _, names in sorted(os.walk(root)):
            for n in sorted(names):
                path = os.path.join(d, n)
                try:
                    h = hashlib.sha1(open(path, "rb").read()).digest()
                except OSError:
                    continue
                if h not in seen and re.search(r"\.\w+$", n):
                    seen.add(h)
                    files.append(path)
    total = 0
    with ProcessPoolExecutor() as pool, open(sys.argv[1], "w") as out:
        for path, found in zip(files, pool.map(sentences, files, chunksize=40)):
            m = re.match(r"(.+)\.(?!gz$)(\w+)(\.gz)?$", os.path.basename(path))
            for s in found:
                out.write(f"{m[1]}({m[2]})\t{s}\n")
                total += 1
    print(len(files), "distinct pages,", total, "sentences")


if __name__ == "__main__":
    main()
