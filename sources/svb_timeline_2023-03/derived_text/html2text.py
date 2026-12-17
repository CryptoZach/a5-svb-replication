"""Render an HTML file to plain text with html.parser (stdlib), one output line per block.

Usage: python3 -I html2text.py <in.html> <out.txt>
Block-level tags start a new line; script/style/head contents are dropped; entities decoded.
A raw '<' in text is handled by the parser, not swallowed by a regex.
"""
import sys
from html.parser import HTMLParser

BLOCK = {
    "p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table",
    "section", "article", "header", "footer", "ul", "ol", "dt", "dd", "blockquote",
    "pre", "hr", "title", "td", "th", "center", "font_block",
}
SKIP = {"script", "style", "noscript", "head_meta_skip"}


class T(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        if tag in BLOCK:
            self.out.append("\n")
        if tag in ("td", "th"):
            self.out.append(" | ")

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag in BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    raw = open(src, "rb").read().decode("utf-8", "replace")
    p = T()
    p.feed(raw)
    p.close()
    text = "".join(p.out).replace("\xa0", " ")
    lines = []
    for ln in text.split("\n"):
        ln = " ".join(ln.split())
        if ln.strip(" |"):
            lines.append(ln)
    open(dst, "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
