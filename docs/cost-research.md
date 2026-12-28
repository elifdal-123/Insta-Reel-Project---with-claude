# How to make each Reel cheaper

Research from 28 December 2026: ten parallel searches over GitHub, Hacker News, other forums and price pages, plus one audit. Reddit blocks the search tool, so it is not covered. Web facts come from search extracts; check live prices before paying.

**Already built in:** picture approval before clips are bought, redoing only a clip (`--redo-clips`), a video model you can switch in `config.yaml`, and buying fewer seconds (clips play at most 10 % slower). The one-redo-per-shot limit was not added; the $7 cap per Reel covers it.

**Result:** about $3.01 per clean Reel instead of $4.40, with Kling 2.6 Pro. Staying on Kling 3.0 Pro would cost $3.70 to $4.03.

**Our test (28 December 2026, $0.70):** Kling 2.6 Pro and 3.0 Pro made the same two shots from the same stills, a hand pouring lentils and a hand stirring onions. In sampled frames, 2.6 kept hands, bowl and pot intact and had the same resolution (1076x1924). The spoon's colour and grain shifted a little, as with 3.0. Two clips are a small sample.

The figures below were worked out before these changes.

## 1. What was settled
| Question | Result |
|---|---|
| Kling 3.0 Pro | $0.112/s silent, $0.168/s with audio. Our config is right; 3-15 s. Invoice not seen |
| Kling 2.6 Pro, `fal-ai/kling-video/v2.6/pro/image-to-video` | $0.07/s silent, $0.14 with audio. `duration` "5" or "10" only. `prompt`, `start_image_url` required; `end_image_url` optional; `generate_audio` defaults to true, so send false. `negative_prompt` exists; `cfg_scale` was not listed, so omit it. Model page: commercial use permitted. Output resolution unverified |
| Veo 3.1 Lite, `fal-ai/veo3.1/lite/image-to-video` | Silent $0.03/s 720p, $0.05/s 1080p. `image_url`; `duration` "4s", "6s", "8s"; `resolution` default 720p; `generate_audio` default true. Commercial use found for Veo 3.1, not Lite. 1080p at 4-6 s unconfirmed |
| Nano Banana 2.1, `google/nano-banana-2.1` and `/edit` | `image_urls` (max 14), `aspect_ratio`, `resolution` 1K/2K/4K, `num_images` 1-4: matches our code. About $0.04 per 1K still; one old page says $0.051 |
| MiniMax H3 in the EU | **Not settled.** The open licence excludes EU, UK, South Korea and US. fal says API output is commercially usable, but third-party terms may apply. One source says the licence also binds hosted use |
| Rounding down (report 5) | Its 28 s needs a 1.155x stretch, over its own 1.15x limit. Correct: 29 s at 1.15x, 30 s at 1.10x |

## 2. Ranking
Real shots: 4.43, 4.67, 4.43, 5.27, 3.43, 3.83, 4.43 s = 30.5 s, billed as 34 s. Stills are $0.56 extra. No model has independent hand or food evidence.

| # | Architecture | Clips | With stills | Realism | EU rights | Ease / break risk |
|---|---|---|---|---|---|---|
| 1 | Current pipeline, Kling 2.6 Pro silent, 3.0 Pro for failed shots | $2.45 | **$3.01** | Same family; one repo saw tools morph | Good | Easy / low |
| 2 | Current Kling 3.0 Pro, less waste | $3.36 | $3.92 | Best known: our own Reel | Good | Easiest / lowest |
| 3 | Veo 3.1 Lite 1080p (4 or 6 s) | $1.90 | $2.46 | Same repo saw Veo morph | Probable | New fields / medium |
| 4 | Kling 3.0 Standard | $2.86 | $3.42 | Untested, perhaps 720p | Good | Easy / low |
| 5 | H3 Max Turbo 768p | $1.44 | $2.00 | fal's ranking covers its dearer sibling | **Unclear** | Upscale / medium |
| 6 | Wan 2.2 Lightning, rented GPU | ~$1.27 | ~$1.83 | Motion halved | Apache 2.0 | Hard / high |

Today: $3.81 + $0.56 = **$4.37**.

## 3. Pick
**Base: number 1, switched on only after the paid test.** Until then, number 2.


**Paid test first**
- Kling 2.6 Pro: saves $1.36 against today, $0.91 against number 2. About two failed clips per Reel erase that.
- Nano Banana 2.1: saves about $0.26 per Reel; the look may shift. Two edits cost about $0.09.
- Veo 3.1 Lite: only if Kling 2.6 fails.

**Optional:** ffmpeg push-in for shot 1, saves $0.45-0.56, but it is not real motion.

**Reject**
- H3: EU rights unclear. Needs written confirmation from fal.
- Hunyuan: licence excludes the EU. Self-hosted Wan: hard, weaker motion.
- Paid upscaling: cancels the saving. 4K still grid: saves little more. Zoom on cooking shots: not real motion.
- Wan 2.2 Turbo, Hailuo, Grok, PixVerse, LTX: no hand evidence or rights unconfirmed.

**Smallest test: $0.70**
1. Shot 5 (hand pouring lentils): existing `still5`, Kling 2.6 Pro, "5", audio off: **$0.35**. Stop if it fails.
2. Shot 3 (hand stirring): existing `still3`: **$0.35**.

Same prompts; compare with the existing Kling 3.0 clips. Pass: hands, spoon and bowl keep their shape, lentils fall naturally, no new objects. Optional Veo Lite 1080p, 4 s, both shots: +$0.40.

Run it outside `make`, in its own folder: the Reel has spent $6.816 of its $7.00 limit.

## 4. Useful repos
| Repo | Licence | Borrow |
|---|---|---|
| [reelforge](https://github.com/shitianfang/reelforge) | MIT | Approval gate before clips |
| [ai-media-pipeline](https://github.com/ParishSynthMind/ai-media-pipeline) | MIT | Cost cap before each call, frame checks |
| [ai-video-factory](https://github.com/WilderC10000/ai-video-factory) | None found: ideas only | Per-model settings, keep still on redo |
| [tiktok-choices](https://github.com/franzsamilo/tiktok-choices) | None found: ideas only | Dear model on hard shots only |
| [Practical-RIFE](https://github.com/hzwer/Practical-RIFE) | MIT | Smoother slowdown |
