"""Markdown from a model, turned into text that social networks show as intended."""

from app.services import brand_check, generation
from app.services.formatting import bold, social_text


def test_bold_uses_unicode_bold_letters_and_digits():
    """Letters and digits become Unicode bold; spaces, punctuation and emoji stay as they are."""
    assert bold("Free 30 days!") == "𝗙𝗿𝗲𝗲 𝟯𝟬 𝗱𝗮𝘆𝘀!"


def test_markdown_becomes_what_a_social_post_shows():
    """**bold** turns bold, * bullets turn into •, *italics* lose their asterisks, hashtags are untouched."""
    text = "**Fast** reviews\n* **One** brief\n- every channel\nIt's *free*. #vibestudio"
    assert social_text(text) == "𝗙𝗮𝘀𝘁 reviews\n• 𝗢𝗻𝗲 brief\n• every channel\nIt's free. #vibestudio"


def test_a_heading_turns_bold_but_a_hashtag_line_does_not():
    """'# Title' becomes a bold line; '#vibestudio' (no space after #) stays a hashtag."""
    assert social_text("# Big news\n#vibestudio") == "𝗕𝗶𝗴 𝗻𝗲𝘄𝘀\n#vibestudio"


def test_fit_formats_social_posts_but_keeps_blog_markdown():
    """A LinkedIn post gets bold letters; a blog keeps its Markdown for the page to render."""
    assert generation.fit("**Fast** reviews", "linkedin") == "𝗙𝗮𝘀𝘁 reviews"
    assert generation.fit("# Title\n\n**Fast** reviews", "blog") == "# Title\n\n**Fast** reviews"


def test_a_banned_word_in_bold_is_still_caught():
    """'𝘀𝘆𝗻𝗲𝗿𝗴𝘆' in bold letters is flagged like 'synergy'."""
    class Kit:
        banned_words = ["synergy"]

    flags = brand_check.check(f"Real {bold('synergy')} here", "linkedin", Kit())
    assert [f["kind"] for f in flags] == ["banned_word"]
