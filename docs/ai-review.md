# AI review: how the AI features work, what they cost, and how to spend less

December 2026. Measured on the local database by running the real prompt builders with a recorder in place
of the model (nothing was sent). Token counts are estimates at about 4 characters a token.

## 1. What calls a model

| Action (where) | Calls | Sent to the model | Room for the answer |
|---|---|---|---|
| **Generate drafts** (new campaign, "generate") | 2: core message, then every channel at once | 350 + 630 tokens | 400 + up to 6,800 |
| **Write with AI** (one post, writer-critic loop) | 2 per round, up to 3 rounds = up to 6 | about 450 (writer) + 530 (critic) per round | writer 500–1,300, critic 900 |
| **Refine** (shorter, punchier, formal, add a stat) | 1 | about 500 | 900 |
| **Copilot** (chat about the brief) | 1, with the last 10 messages | 300 + history | 700 |
| **AI image** (draw, check, maybe redraw) | 1–2 draws + 1–2 vision checks | short prompt; the check sends the whole image | 1,500 for the check |

Every call starts with the campaign context: brand kit (capped at 1,000 tokens), saved corrections, brief and
pinned facts. On today's campaigns that is 100–230 tokens, so **inputs are small; the answers are where the
tokens go.**

Providers are tried in order and a failed one rests for a minute: writing tries Gemini, Groq, then OpenRouter;
the critic tries a second Groq model first, so a model never grades its own writing. Images try Cloudflare,
Together, OpenRouter, then Pollinations. With no key, an offline writer answers, and the studio says so.

## 2. What it costs today

- **Generate drafts, 4 channels:** about 1,000 tokens in and 4,000–6,000 out, because it writes **3 options for
  every channel** (12 posts, 3 of them full blog posts). Creators keep one per channel, so about two thirds of
  the output is thrown away.
- **Write with AI on a blog post:** up to 6 calls and about 6,500 tokens when it needs all 3 rounds. Each round
  rewrites the whole post, even when the critic asked for one sentence to change.
- **One AI image:** up to 4 calls (draw, check, redraw, check). The check sends the full 1080 px image, which is
  the most expensive part on vision models.
- **The quota** counts calls (1 generation each), not tokens. A 6-call blog rewrite costs the same as 6 copilot
  questions.

## 3. Problems found

1. **The offline writer uses up the quota.** When no model answers, the offline fallback still counts as a
   generation (`llm.py`, `generations_used += 1` runs for "fake" too). A team with a broken key burns its quota on
   template text.
2. **3 options per channel by default** is the biggest waste (see above). *Fixed: one post per channel, one call each.*
3. **The critic runs even when the draft already failed the code checks.** A draft with a banned word or the wrong
   length can't pass, whatever the model says, so that critic call only adds scores nobody needs; the code
   checks' findings could go straight back to the writer.
4. **The core message is rewritten on every "generate"**, even when the brief hasn't changed. *Fixed: it is kept until the brief or a pinned fact changes.*
5. **No JSON mode.** Every call asks for JSON in words. When a model wraps or breaks it, the answer is thrown
   away and the offline writer steps in, so the call was paid for and wasted. Groq, Gemini and OpenRouter all
   accept `response_format: {"type": "json_object"}`.
6. **The critic runs at temperature 0.7**, the same as the writer, so the same post can pass once and fail the
   next time. Scoring should be at about 0.2.
7. **The image check sends the full image.** A 512 px copy is enough to judge it and costs a fraction of the
   vision tokens. *Fixed: the critic gets a 512 px JPEG copy.*
8. **The copilot resends the last 10 messages** on every question; long chats grow every call.

## 4. Spending fewer tokens (in order of how much they save)

| Change | Saves | Effort |
|---|---|---|
| 1 option per channel by default, "more options" on demand | about 60% of Generate drafts | small |
| Don't count the offline writer against the quota | no wasted quota | tiny |
| Skip the critic call when the code checks already failed | up to 1 call per failed round | small |
| JSON mode on every text call | fewer wasted calls | small |
| Reuse the core message while the brief is unchanged | 1 call per regenerate | small |
| Critic at temperature 0.2 | steadier scores, fewer extra rounds | tiny |
| Downscale the image to 512 px before the check | most of the vision cost | small |
| Copilot keeps the last 6 messages | 20–40% on long chats | tiny |
| Show tokens per campaign on the admin usage page (they're logged already) | makes the spending visible | medium |

## 5. Image prompts: why free models give weak images

The image prompt is built in `services/images.py` (`build_prompt`):

> *{what the creator typed}*. Drawn as *{style}*. Use the brand colours #7C5CFF, #C8F23A. Composed for a
> instagram post, with a calm area where a headline could go. No text, letters, numbers, logos or watermarks
> anywhere in the image.

The weak link is the first part: an empty box where the creator has to write a good image description. Free
models (FLUX.1 schnell on Cloudflare, Together and Pollinations) only draw what is spelled out. They don't
reason about the post, and they can't ask what was meant. Specific problems:

1. **Colour codes mean little to an image model.** "#7C5CFF" reads as characters; "violet" or "lime green" is
   understood. Name the colours.
2. **"No text, letters…" can backfire.** FLUX has no negative prompt, and naming words can make them appear. A
   positive phrase works better: "clean, unmarked surfaces".
3. **"A calm area where a headline could go" is vague.** "Empty space in the top third" or "subject on the right,
   plain background on the left" is a layout it can follow, and it differs by shape (square Instagram, wide
   LinkedIn).
4. **The post text isn't used at all.** The creator retypes what the post is about.

**What a sharp prompt for a free model looks like** (40–70 words, most important first):

1. **Subject:** one concrete thing doing something ("a student laughing with a coffee cup").
2. **Setting:** where it is ("on sunny campus steps").
3. **Composition:** the shot and where the empty space is ("medium shot, subject on the right, open sky on the
   left").
4. **Light and mood:** ("warm morning light, relaxed and upbeat").
5. **Medium:** the style ("realistic photo, shallow depth of field").
6. **Colours by name:** ("accents of violet and lime green").

Short and specific beats long and poetic: FLUX schnell reads about the first 256 tokens and weights the start
most.

## 6. The image prompt helper (built)

A **"Suggest from post"** button in the image box.

- **One fast text call** (Groq first, the critic's quick model) reads the post, the brief's audience and offer,
  the brand tone and the channel shape, and writes **3 prompt ideas** that take different angles: a scene with
  people, the product up close, and an abstract or graphic idea. Each follows the six-part recipe above, with
  colours named and empty space placed for the channel. The call is about 400 tokens in and 300 out, a third of
  one draft.
- **The creator picks one.** It fills the description box, where they can still edit it, and they press make.
- **Offline fallback:** with no AI key, a plain-code builder makes one prompt from the recipe (the brief's
  audience and offer, the style, colours named from the brand kit), so the button always works.
- **Fixes to `build_prompt` as well:** colour names instead of codes, a layout phrase per channel shape, and
  positive wording instead of "no text".
- **Tests:** the prompt has all six parts and named colours, the offline builder works with no key, it uses one
  generation, and the demo server does the same.
