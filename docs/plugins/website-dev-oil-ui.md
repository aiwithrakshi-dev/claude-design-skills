# website-dev-oil-ui: what it runs on your machine

One skill, `oil-ui`. Its instructions are written in Chinese; it tells Claude to reply in your language. The helper
scripts are in `plugins/website-dev-oil-ui/skills/oil-ui/scripts/`, and all of them are optional.

| Script | Needs | What it does |
|---|---|---|
| `shoot.mjs` | Node.js 22+ and Chrome, Chromium or Edge (`CHROME_PATH` picks one); ffmpeg to record video | Screenshots and basic checks of a page |
| `prep-image.mjs` | Node.js 22+ and the same browsers | Resizes, crops and converts local images for the web |
| `curate-media.mjs` | Node.js 22+; ffmpeg and ffprobe for contact sheets | Searches public museum and archive collections and downloads media |
| `build_explorer.py` | Python 3 | Builds an offline side-by-side page of design directions |
| `measure_reference.py` | Python 3 and Pillow | Samples colours and layout proportions from a reference image |
| `oiloil-image.mjs` | Node.js 22+ and an Oil account | Generates or edits images with paid Oil credits |
| `check_update.sh`, `check_update.py` | Python 3 | Looks for a newer version of the skill |

## Image generation can spend credits

`oiloil-image.mjs` sends your prompt and any reference image to `api.oiloil.org` and charges your Oil credits. Once you
have chosen it as your image tool (`pref set oiloil`), the skill uses it without asking each time while you are logged in
and have enough balance. To use Claude's own image tool instead, run `node scripts/oiloil-image.mjs pref set host`.

## Update check

The skill may run the update check when it loads. The check reads the public version list from `ui.oiloil.org`, at most once
every 10 minutes, and uploads nothing from your project. It updates the skill only when run with `--update`.

The skill's `allowed-tools` pre-approve exactly these commands, so Claude Code runs them without asking while the skill is
active: `sh *check_update.sh*`, `python3 *check_update.py*`, `python *check_update.py*` and `py -3 *check_update.py*`.
The skill pre-approves nothing else.

- `OIL_NO_UPDATE_CHECK=1` turns the check off.
- `OIL_NO_AUTO_UPDATE=1` limits it to a notice.

An update replaces the files this repository packaged with the author's newer ones, using
`npx github:oil-oil/oil-cli` at a fixed commit.
