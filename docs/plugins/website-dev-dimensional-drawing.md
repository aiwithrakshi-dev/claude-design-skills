# website-dev-dimensional-drawing: what it produces and needs

2 skills by Enes Ozturk ([enesozturk/dimensional-drawing](https://github.com/enesozturk/dimensional-drawing)): one draws
a monochrome spec sheet of a component, the other turns that sheet into a short film (about 11 seconds).

## The drawing

`dimensional-drawing` writes one HTML file (on claude.ai, an Artifact). To measure a real component it renders the source
you point it at with Playwright, and it takes a screenshot of the finished sheet to check for overlapping labels. The
example sheets load the Arimo font from Google Fonts and fall back to Helvetica or Arial without it.

## The film

| Where you are | What it needs |
|---|---|
| claude.ai with the **Motion** artifact type | Nothing to install. This is the path the skill is tuned for. |
| Anywhere else | Node.js 18 or later and `ffmpeg` on your `PATH`. |

Outside claude.ai, run `npm install` in `skills/dimensional-drawing-motion/adapters/headless/`. It installs Playwright
and **downloads its Chromium build**. Then `node render.mjs --scene <scene.js> --css <base.css> --out film.mp4` renders
the film (1920 × 1080, 60 fps by default). Set `CHROMIUM_PATH` to use a Chrome or Chromium you already have, and
`--ffmpeg` if `ffmpeg` is somewhere else. The `README.md` in that folder lists every option.

The renderer's `player.html` also asks Google Fonts for Arimo while it renders. Offline it falls back to Helvetica or Arial,
which `render.mjs` says have the same metrics.
