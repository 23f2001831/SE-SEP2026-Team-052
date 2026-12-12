"""OpenAPI patterns for text the server trims before checking it.

Each pattern documents what a field's validator already enforces. The validator stays the only check, so a
bad value still gets its plain-language message rather than "String should match pattern ...".

Whitespace is spelled out as the characters Python's str.strip() and str.split() remove, because \\s matches
different characters in Python, in Pydantic's regex engine and in JSON Schema (U+001C to U+001F, for one).
JSON Schema patterns are unanchored: a value matches if any part of it does.
"""

_WHITESPACE = r"\t-\r\x1c-\x20\x85\xa0  -     　"
_SPACE = f"[{_WHITESPACE}]"
_TEXT = f"[^{_WHITESPACE}]"
_ANY = r"[\s\S]"

NOT_BLANK = _TEXT
AT_LEAST_2_AFTER_TRIM = f"{_TEXT}{_ANY}*{_TEXT}"
AT_LEAST_3_AFTER_TRIM = f"{_TEXT}{_ANY}+{_TEXT}"
# Collapsing runs of whitespace to one space leaves 3+ characters: three non-space characters, or two words.
AT_LEAST_3_AFTER_COLLAPSE = f"{_TEXT}(?:{_ANY}*{_TEXT}){{2}}|{_TEXT}{_SPACE}+{_TEXT}"
# A hashtag the brand kit keeps: optional #s, then letters, digits or _ with at least one letter or digit.
HASHTAG = f"^{_SPACE}*#*\\w*[^\\W_]\\w*{_SPACE}*$"


def documented(pattern: str) -> dict[str, str]:
    """json_schema_extra that shows a pattern in OpenAPI without Pydantic enforcing it."""
    return {"pattern": pattern}
