# website-dev-stageshow: what it needs, and brand artwork

One skill, `stageshow`, by Benji Taylor ([benjitaylor/skills](https://github.com/benjitaylor/skills)): a React kit, examples and a preview
"playground" for faux product UI, plus scripts that film a scene in a browser and check it.

## To use the kit in a project

Claude copies `kit/` into your project. It needs React 18 or later, `react-dom` and `lucide-react`. Its components import
their own CSS and it uses no animation library.

## To preview and film

| Task | Needs |
|---|---|
| `npm install`, then `npm run dev` in the skill folder | Node 20.19 or later and network access. |
| `node scripts/film.mjs <url> ...`; `layout.mjs <url>` and `jumps.mjs <url>` start the same browser | `playwright-core` (a dev dependency in the skill's `package.json`; each script says to run `npm i -D playwright-core` when it is missing) and an installed Google Chrome, or `CHROME_PATH` pointing to a Chrome or Chromium binary. |
| `node scripts/class-clash.mjs <folders>` (or `npm run check:css`) | `postcss`, also a dev dependency (`npm install -D postcss` when it is missing). It only reads `.css` files and prints what it finds; it does not open a browser or write a file. |

On macOS and Linux `npm run dev` serves the preview through [portless](https://www.npmjs.com/package/portless) at
`http://stageshow.localhost:1355` (an optional dependency: if npm skipped it, run `npm install --include=optional`). On
Windows it starts Vite directly and prints the address. The playground does not fetch fonts or photographs from outside.

## Files the scripts write

Of the scripts, only these write files, and relative paths are taken from the folder you run them in:

- `film.mjs` saves its contact sheet to `shots/film.png` by default (`--out` changes the path; the folder is created) and, with
  `--report <file>`, a JSON report of its findings.
- `layout.mjs` and `jumps.mjs` write a JSON report only when you pass `--report <file>`; `layout.mjs` also writes a PNG only
  with `--screenshot <file>`.

Add `shots/` to `.gitignore` if you do not want the sheets committed.

## Product names and artwork

The examples imitate real products and the kit includes brand artwork (`kit/brands/`) and app icons
(`assets/app-icons.ts`). Those names and marks stay with their owners: the skill's MIT license grants no trademark rights,
and the app icons are not covered by it at all. Check that you may use a mark before it appears on your site. See the
skill's `NOTICE.md` and `kit/brands/SOURCES.md` for where each file came from.
