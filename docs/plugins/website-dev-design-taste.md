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

## Files in your project

The scripts keep their state in `.taste-skill/` (the build marker, rounds, waivers and history). Add it to `.gitignore`
if you do not want it committed.

## Downloads and credits

The photo script can fetch stand-in photographs from Unsplash (through `picsum.photos`) and Wikimedia Commons, and the
icon script fetches icons from `cdn.jsdelivr.net`, so both need network access. Commons files may be CC BY or CC BY-SA,
which require credit: `scripts/photos.mjs credits` produces the footer line and the credits list. Keep them on the site.
