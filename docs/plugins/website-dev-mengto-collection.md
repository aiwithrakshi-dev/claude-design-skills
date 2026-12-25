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
| ElevenLabs (`ELEVENLABS_API_KEY`) | `create-ai-avatar`, `digital-twin`, `elevenlabs-tts`, `html-reel` |
| HeyGen (`HEYGEN_API_KEY`) | `create-ai-avatar` |
| Fil (fil.design) | among others `digital-twin`, `html-reel`, `html-demo`, `making-of-film`, `url-to-motion-design` |
| Higgsfield | among others `genjutsu-scene`, `room-short-9x16`, `long-video-to-short` |

Generating voice, images or video on these services uses your credits or balance.

`create-ai-avatar` uploads your own footage (up to 200 MB) to HeyGen to train a digital twin, which its SKILL.md prices at about $2.13
and says to confirm with you first, and it clones your voice on ElevenLabs. It and `elevenlabs-tts` read the API keys from the
environment or from `.env.local` / the nearest `.env` file. Only use footage of yourself or of someone who agreed: the skill says the
consent is on you.

## Local tools

- ffmpeg: the video, capture and reel skills, such as `browser-video-recording`, `html-reel` and `long-video-to-short`.
- `digital-twin` also lists `whisper-cli`, Python 3.12 and Swift (macOS only) among its local tools.
- `yt-dlp` reads YouTube and Vimeo links for `html-reel` and `url-to-motion-design`; both read X posts through the public
  `api.fxtwitter.com`, so those skills send the link you give them to that service.
- `html-reel` can ask you to create a Python virtual environment at `~/.venvs/decursor` and `pip install` OpenCV and NumPy into it
  (its step for removing the cursor from a screen recording).
- Many skills ship their own scripts in a `scripts/` folder. Read a script before you let Claude run it.

## Written for one person's setup

The collection comes from Meng To's own workflow. Some skills refer to his voice, projects or private skills (names
starting `meng-`), which are not included. Bring your own accounts and assets.
