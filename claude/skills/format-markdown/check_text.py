"""Check that a reformatted markdown file keeps the original text: same words, same order.

Markdown markup and whitespace are ignored, so headings, list markers, tables, code fences,
emphasis and line breaks may change freely. Works for text without spaces between words (CJK).

    python3 -I check_text.py ORIGINAL FORMATTED
"""

import difflib
import re
import sys

LINE_MARKERS = re.compile(
    r"^[ \t]*(?:#{1,6}|>|[-*+•◦▪●‣–—]|\d+[.)]|[a-z][.)])?[ \t]*(?:\[[ xX]\]|[☐☑☒✓✔])?[ \t]+",
    re.MULTILINE,
)
TABLE_RULE = re.compile(r"^[ \t]*\|?[ \t]*:?-{3,}:?[ \t]*(?:\|[ \t]*:?-{3,}:?[ \t]*)*\|?[ \t]*$", re.MULTILINE)
FENCE = re.compile(r"^[ \t]*(?:```|~~~)[\w+-]*[ \t]*$", re.MULTILINE)
HRULE = re.compile(r"^[ \t]*(?:[-*_][ \t]*){3,}$", re.MULTILINE)
INLINE = re.compile(r"\*\*|__|`|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)|\|")
TOKEN = re.compile(r"[A-Za-z0-9_]+|\S")


def tokens(text: str) -> list[str]:
    for pattern in (TABLE_RULE, FENCE, HRULE):
        text = pattern.sub(" ", text)
    text = LINE_MARKERS.sub(" ", text)
    text = INLINE.sub(" ", text)
    return TOKEN.findall(text)


def main() -> int:
    original, formatted = (open(p, encoding="utf-8").read() for p in sys.argv[1:3])
    a, b = tokens(original), tokens(formatted)
    if a == b:
        print(f"OK: {len(a)} tokens preserved")
        return 0
    print("TEXT CHANGED (- original, + formatted):")
    for line in difflib.unified_diff(a, b, lineterm="", n=3):
        if not line.startswith(("---", "+++")):
            print(line)
    return 1


if __name__ == "__main__":
    sys.exit(main())
