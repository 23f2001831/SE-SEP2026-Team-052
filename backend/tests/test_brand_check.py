"""The deterministic brand and channel check."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.brand_check import CHANNEL_LIMITS, check

pytestmark = pytest.mark.api("brand_check.check(body, channel, kit)")

KIT = SimpleNamespace(banned_words=["synergy", "game-changer"])


def test_clean_post_has_no_flags():
    """A short post with no banned words and few hashtags gets no flags."""
    assert check("Our spring line is live. #vibestudio", "linkedin", KIT) == []


def test_banned_words_match_whole_words_in_any_case():
    """'Synergy' and 'GAME-CHANGER' are flagged; 'synergyX' is not a whole-word match."""
    flags = check("Synergy with a GAME-CHANGER. synergyX", "linkedin", KIT)
    assert [f["kind"] for f in flags] == ["banned_word", "banned_word"]
    assert "“synergy”" in flags[0]["message"] and "“game-changer”" in flags[1]["message"]


def test_too_long_for_the_channel():
    """A post one character over a channel's limit is flagged with its length and the limit."""
    limit = CHANNEL_LIMITS["facebook"].chars
    flags = check("a" * (limit + 1), "facebook")
    assert flags == [{"kind": "length", "message": f"{limit + 1} characters; facebook allows {limit}"}]


@pytest.mark.parametrize("channel,allowed", [("instagram", 3), ("linkedin", 5), ("blog", 0)])
def test_hashtag_limit_per_channel(channel, allowed):
    """One hashtag over the channel's limit is flagged; exactly the limit is not."""
    at_limit = " ".join(f"#t{i}" for i in range(allowed)) or "no tags"
    assert check(at_limit, channel) == []
    over = check(at_limit + " #extra", channel)
    assert [f["kind"] for f in over] == ["hashtags"]


def test_no_kit_still_checks_the_channel():
    """Without a brand kit, length and hashtags are still checked."""
    assert [f["kind"] for f in check("#a #b #c #d", "instagram", None)] == ["hashtags"]
