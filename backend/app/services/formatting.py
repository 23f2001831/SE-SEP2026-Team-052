"""Turning a model's Markdown into text social networks actually show.

LinkedIn, Instagram and Facebook don't render Markdown: "**Fast**" appears with its asterisks.
The bold you see in real posts is made of Unicode's bold letters (𝗙𝗮𝘀𝘁), so **bold** becomes
those letters, "* item" bullets become "• item", and leftover asterisks go. A blog keeps its
Markdown, since a blog page renders it.

The bold letters read back as plain letters after NFKC normalisation, which is how the brand
checker still finds a banned word written in bold.
"""

from __future__ import annotations

import re

# Where Unicode's sans-serif bold letters start (the style LinkedIn posts use)
_BOLD_UPPER, _BOLD_LOWER, _BOLD_DIGIT = 0x1D5D4, 0x1D5EE, 0x1D7EC


def bold(text: str) -> str:
    """``text`` in Unicode bold letters and digits; anything else (spaces, punctuation, emoji) stays as it is."""
    out = []
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(chr(_BOLD_UPPER + ord(ch) - ord("A")))
        elif "a" <= ch <= "z":
            out.append(chr(_BOLD_LOWER + ord(ch) - ord("a")))
        elif "0" <= ch <= "9":
            out.append(chr(_BOLD_DIGIT + ord(ch) - ord("0")))
        else:
            out.append(ch)
    return "".join(out)


_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]+(.+)$", re.MULTILINE)  # "# Title" (a hashtag has no space after #)
_BULLET = re.compile(r"^[ \t]*[*\-+][ \t]+", re.MULTILINE)  # "* item", "- item", "+ item"
_STRONG = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_EMPHASIS = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")  # *word*, not 2*3*4


def social_text(text: str) -> str:
    """Markdown as a social post shows it: bold letters for bold and headings, • for bullets, no stray asterisks."""
    text = _HEADING.sub(lambda m: bold(m.group(1).strip().strip("*")), text)
    text = _BULLET.sub("• ", text)
    text = _STRONG.sub(lambda m: bold(m.group(1) or m.group(2)), text)
    text = _EMPHASIS.sub(lambda m: m.group(1), text)
    return text.replace("**", "")
