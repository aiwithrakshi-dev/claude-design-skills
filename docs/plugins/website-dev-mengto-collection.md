# website-dev-mengto-collection: what some skills need and do

223 skills. Most only guide the code Claude writes. The ones below also need tools or accounts, spend money, or publish.
The same skills are in the all-in-one bundle.

## Publishing without a prompt

- `workflow-ship-change` can be started by Claude on its own at the end of a change. It tells Claude that pushing to the
  project's repository and publishing its live site are already authorised, so it does not ask first, except for the cases
  its guardrails list (such as an upload over 50 MB or a force-push). Read it before you install this plugin in a project
  with a live site, and give your own rule in the project's `AGENTS.md`, which the skill says wins.
- `publish-project-to-github` creates a repository and can turn on GitHub Pages.
- `workflow-ship-change` carries `scripts/push-main.sh`, which pushes HEAD straight to `origin/main` (a fast-forward only, never a
  force; it stops over 50 MB and asks first).
- Skills whose job is a release: `release-threeui-demo` registers and uploads a demo to the ThreeUI catalog and saves social-post
  drafts in Fil (it posts only when asked), `ship-web-games` deploys a game and tests the live site, and
  `build-daily-inspiration-sites` makes private Sites deployments.
- `workflow-threads-manager` reads the transcripts of your other Claude sessions on the project (`list_events`), can message or
  restart them, and archives the ones it judges finished.
- Two skills end by committing to your repository, though neither says to push. `x-bookmark-quote-posts` commits one dated file
  under `data/x-growth/bookmark-quote-posts/`. `daily-ui-inspiration-capture` commits a dated `articles/` folder and adds it with
  `git add -f`, because `articles/` is often ignored.
- `x-bookmark-quote-posts` reads your X account: your bookmarks and your latest 100 posts, in a browser session signed in to X
  (it names the Codex in-app browser). It says never to post, reply, like, follow or message on X.

## Accounts and paid services

| Service | Skills that use it |
|---|---|
| ElevenLabs (`ELEVENLABS_API_KEY`) | `create-ai-avatar`, `digital-twin`, `elevenlabs-tts`, `html-reel`; `genjutsu-scene`, `html-explainer-video`, `long-video-to-short` and `room-short-9x16` also name a cloned ElevenLabs voice or its music |
| HeyGen (`HEYGEN_API_KEY`) | `create-ai-avatar` trains the twin; `digital-twin`, `genjutsu-scene`, `html-explainer-video`, `html-reel`, `long-video-to-short` and `making-of-film` can put that twin on camera |
| RunPod | `room-short-9x16` renders in Blender on a rented GPU; its SKILL.md says to state the hourly price and the estimated total first |
| Fil (fil.design) | among others `digital-twin`, `html-reel`, `html-demo`, `making-of-film`, `url-to-motion-design` |
| Higgsfield | `digital-twin` ships `scripts/hf_seedream_batch.sh`, which runs Seedream 5 Pro through the signed-in `higgsfield` CLI for every prompt file, at most 8 at a time, about 2.5 credits a still (its header says so); among others `genjutsu-scene`, `room-short-9x16`, `long-video-to-short` |

Generating voice, images or video on these services uses your credits or balance.

`create-ai-avatar` uploads your own footage (up to 200 MB) to HeyGen to train a digital twin, which its SKILL.md prices at about $2.13
and says to confirm with you first, and it clones your voice on ElevenLabs. It and `elevenlabs-tts` read the API keys from the
environment or from `.env.local` / the nearest `.env` file. Only use footage of yourself or of someone who agreed: the skill says the
consent is on you.

## Local tools

- ffmpeg: the video, capture and reel skills, such as `browser-video-recording`, `html-reel` and `long-video-to-short`.
- `digital-twin` also lists `whisper-cli`, Python 3.12 and Swift (macOS only) among its local tools.
- `browser-video-recording` needs Python with Pillow, plus `ffmpeg` and `ffprobe`. It also names the DreamCut recorder
  (`dreamcut record --app "<app>"`) for recording an app window on screen, only when you have it. Its renderer has a fallback that
  runs macOS `screencapture` and briefly puts an overlay over the screen to copy the live cursor; the skill says never to
  rely on it, and to pass a transparent cursor image (`cursor_asset`) every time.
- `yt-dlp` reads YouTube and Vimeo links for `html-reel` and `url-to-motion-design`; both read X posts through the public
  `api.fxtwitter.com`, so those skills send the link you give them to that service.
- `html-reel` can ask you to create a Python virtual environment at `~/.venvs/decursor` and `pip install` OpenCV and NumPy into it
  (its step for removing the cursor from a screen recording).
- Many skills ship their own scripts in a `scripts/` folder. Read a script before you let Claude run it.

## Stock images

- `aura-asset-images` sends Claude to aura.build/assets and lists image URLs on a Supabase storage address (the form Aura's
  thumbnails take). A page that uses one as an image source loads it from there, and the skill says nothing about their licence.
- `unsplash-asset-images` lists Unsplash photo pages, says to use Unsplash's Download button and to avoid Unsplash+ images.
- `company-logos` and `solar-duotone-bold` only name Iconify's Simple Icons and Solar Duotone Bold sets; they do not say how to
  load them.

## Pages and scripts that load from other sites

- The `demo.html` of `3d-cloth-material`, `3d-metal-material`, `3d-orbit-inspect-demo`, `3d-paper-material`,
  `3d-wood-lighting-scorecard` and `3d-wood-material` loads three.js 0.169.0 from `unpkg.com`; `game-dev-character-model`'s
  `assets/viewer.html` loads three.js 0.170.0 from `cdn.jsdelivr.net`. Without a connection their 3D scene does not start.
- Those six demos, the `demo.html` of `fire-paper-loader`, `horizontal-scroll-scenes` and `paper-cinder-transition`, and the two
  lab pages of `url-to-motion-design` (`screening.html`, `template.html`) link their fonts from Google Fonts, so a browser that
  opens them asks `fonts.googleapis.com` and `fonts.gstatic.com` for them.
- Two scripts do the same: `html-reel`'s `preview-reel.mjs` links the caption font from Google Fonts in the headless Chromium
  that renders its preview, and `html-explainer-video`'s `read-look.mjs` writes a Google Fonts `@import` into the look CSS it
  generates.
- `html-reel`'s `preview-reel.mjs` also downloads every entry of the plan's `sfx` list that is given by `id` (`click`,
  `pop-soft`, ...) as an mp3 from `https://fil.design/video-kit/3/sfx/<id>.mp3` into its temporary folder, which it deletes at
  the end unless you pass `--keep`. An entry given as a `file` is not downloaded, and a failed download stops the script with an
  error that names the effect and the HTTP status.

## Written for one person's setup

The collection comes from Meng To's own workflow. Some skills refer to his voice, projects or private skills (names
starting `meng-`), which are not included. Bring your own accounts and assets.

`game-dev-combat-animation` is distilled from work on a game called Thornvigil. Its `scripts/install.sh` copies `scripts/tools/`
into `.dream-loop/moves/` of a Thornvigil checkout, because the tools import files from the checkout (`../../src`), and stops
with "not a Thornvigil checkout" in any other folder. It also stops unless the checkout's `.gitignore` lists `.dream-loop/`.

Several skills were written for Codex, not Claude. `x-bookmark-quote-posts`, `write-like-meng-on-x`, `daily-ui-inspiration-capture`,
`browser-video-recording` and a few more name "the Codex in-app browser", most of them adding "not Chrome"; the first two stop
and report the blocker when it cannot attach. `codex-gpt-image-2-5-flare` uses Codex's built-in image generation, and
`build-daily-inspiration-sites` creates one Codex task per site when you ask for separate tasks. `write-like-meng-on-x` opens
Meng To's own X profile (x.com/MengTo) in that browser to refresh its tweet corpus and edits files in its own `references/` folder.
`landing-page-to-tutorial` carries `scripts/watch-codex.py`, which reads today's session files under `~/.codex/sessions`
(read-only) and writes `codex-runs.json` next to the script.

## Links to files that are not in the plugin

The plugin leaves out the original repository's `demo/` folders, demo videos and preview images (its `NOTICE.md` lists demo pages, videos and previews as removed to
keep the download small), but the skill text still links to them. 45 of the 223 skills link `demo/index.html` and 14 link `demo/PROMPT.md`; `3d-harbour-water`,
`animate-procedural-birds` and `control-camera-lenses` also link scripts under `demo/assets/`; `build-3d-character-selector`,
`build-lens-raindrops` and `build-point-cloud-scan` link `assets/demo.mp4`; `build-ultra-realistic-game-interiors` links
`assets/four-room-look.jpg`; and `generate-reference-inspired-brand-worlds` links five example images. None of those folders
exists in the plugin, so each of those links opens nothing. The files are in the original repository (`MengTo/Skills`).
