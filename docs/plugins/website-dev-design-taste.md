# website-dev-design-taste: the finish gate, and what it needs

One skill, `design-taste-frontend` (tasteskill 2.5.1), by Leonxlnx
([Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill)). It is more than instructions: it brings its own assets
and checking scripts, and it declares a hook.

## Needs

Node.js 22 or later and Chrome, Edge or Chromium (`ffmpeg` is optional).

## The Stop hook

The skill's `SKILL.md` declares a Claude Code **Stop hook** that runs `scripts/gate.mjs` when Claude is about to finish.

- With no build in progress it lets Claude finish.
- Once a build is started (`.taste-skill/build.json`), it checks the page in headless Chrome and **can stop Claude from
  finishing** until the failures are fixed. By default it allows three rounds of fixes and then reports what is left.
  A run can take several minutes on a large page (the whole check stops at 9.5 minutes).
- To end a build yourself, tell Claude to stop or to ship the page as it is. It records that with `gate.mjs --done` and
  later stops are allowed.
- It cannot hold Claude back for ever. Every stop is allowed once the rounds are used up and the open failures are reported,
  once the build has been idle for 24 hours, and after a limited number of blocks: the rounds plus four for one build (seven by
  default), or 30 in six hours in one folder.
- It only checks a local page: a file, or a URL on `localhost`, `127.0.0.1`, `[::1]`, `*.localhost` or `*.test`. A page at any
  other address is not checked: the gate reports `GATE: SETUP` and asks for a local one.

## Files in your project

The scripts keep their state in `.taste-skill/` (the build marker, rounds, waivers and history). Add it to `.gitignore`
if you do not want it committed.

Outside your project the scripts use the system temporary folder (or the folder in `TASTE_SKILL_TMP`):

- When a check is run by hand, headless Chrome gets its own profile folder there (`taste-skill-shoot-<pid>` for `shoot.mjs`,
  and likewise for `effects.mjs`, `moments.mjs`, `icons.mjs` and `perf.mjs`). `icons.mjs` and `perf.mjs` delete theirs when
  they finish; `shoot.mjs`, `effects.mjs` and `moments.mjs` do not, so those folders pile up until you delete them. The
  Stop hook uses profile folders of its own and removes them.
- `icons.mjs` keeps the icon sets it downloaded in `taste-skill-icons-cache` (or the folder in `TASTE_SKILL_ICON_CACHE`). It
  refuses a cache that sits inside the site's output folder, so the cache cannot be published with the site.
- Only if you set `TASTE_SKILL_RECENT=<file>` do the palette and photo scripts remember their picks across projects in
  that one file. Unset, that file is not used.

## Downloads and credits

The pages the skill builds load their fonts from Google Fonts: `start.mjs` prints the `fonts.googleapis.com` and
`fonts.gstatic.com` link tags that go into each page's `<head>`, so every visitor's browser contacts Google when it opens the
page. Replace them with self-hosted font files if your site cannot do that.

The photo script can fetch stand-in photographs from Unsplash (through `picsum.photos`) and Wikimedia Commons, and the
icon script fetches icons from `cdn.jsdelivr.net`, so both need network access. Commons files may be CC BY or CC BY-SA,
which require credit: `scripts/photos.mjs credits` produces the footer line and the credits list. Keep them on the site.

The map section (`fx-map`) is baked once, when you build the site: `assets/components/fx-map/bake.mjs` sends the box around the
place you give it (`--lat`, `--lon`) to the public Overpass server `overpass-api.de` and tries up to three times. Use
`--endpoint` for another server, or `--in` to read a saved answer and send nothing. The finished page loads no map service and
needs no key. The data is OpenStreetMap's (ODbL): its credit goes in the footer's one credits line.
