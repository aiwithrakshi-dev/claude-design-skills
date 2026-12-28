# website-dev-oil-ui: what it runs on your machine

One skill, `oil-ui`. Its instructions are written in Chinese; it tells Claude to reply in your language. The helper
scripts are in `plugins/website-dev-oil-ui/skills/oil-ui/scripts/`, and all of them are optional.

| Script | Needs | What it does |
|---|---|---|
| `shoot.mjs` | Node.js 22+ and Chrome, Chromium or Edge (`CHROME_PATH` picks one); ffmpeg to record video | Screenshots and basic checks of a page |
| `prep-image.mjs` | Node.js 22+ and the same browsers | Resizes, crops and converts local images for the web |
| `curate-media.mjs` | Node.js 22+; ffmpeg and ffprobe for contact sheets | Searches public museum and archive collections and downloads media |
| `build_explorer.py` | Python 3.10 or later (an older Python stops with a message) | Builds an offline side-by-side page of design directions: `style-explorer.html`, next to its input unless `--output` names another path. It keeps an existing file unless you add `--force`, and refuses to write into the skill's own folder |
| `measure_reference.py` | Python 3; Pillow is optional (without it only standard 8-bit PNG files can be read) | Samples colours and layout proportions from a reference image |
| `oiloil-image.mjs` | Node.js 22+ and an Oil account | Generates or edits images with paid Oil credits |
| `check_update.sh`, `check_update.py` | Python 3 | Looks for a newer version of the skill |

## Image generation can spend credits

`oiloil-image.mjs` sends your prompt and any reference image to `api.oiloil.org` and charges your Oil credits. Once you
have chosen it as your image tool (`pref set oiloil`), the skill uses it without asking each time while you are logged in
and have enough balance. To use Claude's own image tool instead, run `node scripts/oiloil-image.mjs pref set host`.

The script never logs you in. It reads your token from `OIL_TOKEN`, or from `config.json` in the oil config folder, and when
there is none it tells you to run `npx github:oil-oil/oil-cli login`. That command fetches the author's CLI from the
repository's default branch, not a fixed commit (only the update check below uses a fixed commit), so read what it will run
before you do.

## Files it writes outside your project

- `pref set` and `pref clear` write `preferences.json` next to `config.json`, in `~/.config/oil/` (`$XDG_CONFIG_HOME/oil`, or
  `%APPDATA%\oil` on Windows). The script only reads `config.json`.
- The update check keeps its notes in `~/.local/state/oil/` (`$XDG_STATE_HOME/oil`, or `%LOCALAPPDATA%\oil` on Windows): the
  public version list it last fetched, and what it has already told you so that it does not repeat itself daily.
- Before it sends a paid image request, `oiloil-image.mjs` makes an `oiloil-image-*` folder in the system temporary folder, so a
  response that arrives but cannot be saved can be recovered instead of paid for twice. The folder is removed unless
  something needs recovering.

## What `curate-media.mjs` downloads and writes in your project

It queries public collections (Poly Haven, the V&A, the Library of Congress, Wellcome Collection, NASA, Wikimedia Commons,
the Met, the Art Institute of Chicago, the Cleveland Museum of Art, Japan Search and the Rijksmuseum) and, for `fetch`, can
download any URL you give it.

- `fetch` saves files into `assets/` in the folder you run it from, or into `--dir`; one file may be up to 256 MB (`--max-mb`,
  at most 2048) and a download times out after 180 seconds.
- `search` and `preview` keep their results in `.curate-cache.json` in that folder (`--cache` picks another file). With
  `--sheet` they also write `candidates.png` and `candidates.html` into `--dir`, and `fetch --sheet` writes `sheet.png` and
  `sheet.html` there.
- A file fetched from a URL is recorded with its rights as unverified, and what the collections allow differs by item: check
  a file's license before it goes live. Add `.curate-cache.json` to your `.gitignore` if you do not want it committed.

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
