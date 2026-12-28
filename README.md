# Daily AI cooking Reels

Makes and posts one Instagram Reel a day: one recipe, each from a different cuisine, from raw ingredients to finished plate.

- **Start here:** [docs/SETUP.md](docs/SETUP.md)
- **Which video tool and why:** [docs/video-tool-comparison.md](docs/video-tool-comparison.md)
- **How to make it cheaper:** [docs/cost-research.md](docs/cost-research.md)

## How a Reel is made

1. The next recipe comes from `recipes/library.yaml` (7 shots each).
2. A free voice on your computer reads the narration. Its length sets the length of each shot.
3. fal.ai draws 7 matching still pictures (about $0.56). You approve them, then it turns each into a short clip.
4. ffmpeg joins them with voice, captions and an "AI-generated video" label.
5. You watch it and approve it.
6. It is posted with the recipe as text and Instagram's own AI label.

## Commands

| Command | What it does |
|---|---|
| `python -m reels preview` | Free test video with placeholder pictures |
| `python -m reels status` | What is made, posted, left and missing |
| `python -m reels make` | Draws the pictures for the next Reel (about $0.56) |
| `python -m reels approve NAME` | First time: pictures are fine, buy the clips (about $2.45). Second time: the Reel may be posted |
| `python -m reels make NAME --redo 3,5` | New pictures and clips for shots 3 and 5 |
| `python -m reels make NAME --redo-clips 3,5` | New clips from the same pictures ($0.35 each). Add `--model kling-3.0-pro` for a hard shot ($0.45 to $0.56) |
| `python -m reels publish` | Posts the next approved Reel, at most one a day |
| `python -m reels daily` | Posts today's, then makes the next ones |

## Built-in rules

- **Honest:** the AI label is on screen throughout, the post text says the dish was not cooked or tested, and Instagram's label is always requested. Common phrases such as "I cooked" or "tested" are blocked in recipes.
- **Original:** every picture is generated from text. No other creator's video is ever used.
- **Spending:** it stops before going over $7 per Reel or $180 per month (`config.yaml`). A crash does not pay twice for finished clips.
- **Posting:** an interrupted post is never repeated automatically.

After 14 recipes it stops rather than repeating. Add more to `recipes/library.yaml` in the same format.
Recipes are AI-written and untested, so check quantities, cooking temperatures and allergens before approving.

Tests: `python -m pytest`
