# website-dev-frontend-slides: what it runs on your machine

One skill, `frontend-slides`, which writes HTML presentations. Making a deck needs nothing installed. Its three helper
scripts, in `plugins/website-dev-frontend-slides/skills/frontend-slides/scripts/`, do more.

| Script | Needs | What it does |
|---|---|---|
| `extract-pptx.py <input.pptx> [output_dir]` | Python with `pip install python-pptx` | Reads a PowerPoint file. Writes its pictures to `assets/` and its text and notes to `extracted-slides.json`, in `output_dir` (default: the current folder) |
| `export-pdf.sh <deck.html> [out.pdf] [--compact]` | Node.js | Screenshots every `.slide` element at 1920×1080 (`--compact`: 1280×720) and makes a PDF, then opens it. Each run installs the Playwright npm package into a temporary folder and deletes that afterwards; the Chromium browser it downloads (`npx playwright install chromium`) goes to Playwright's own per-user cache, outside that folder, and stays there for later runs |
| `deploy.sh <folder or deck.html>` | Node.js and a Vercel account | Publishes the deck with `vercel deploy --yes --prod` to a public URL. Runs `npm install -g vercel` if the Vercel CLI cannot be run |

## Before you publish a deck

- Given a folder, `deploy.sh` uploads the whole folder. Keep notes, sources and other private files out of it.
- Given a single HTML file, it copies the files the page points to with `src`, `href` or `url()`, plus an `assets/` folder
  next to it.
- To take a deck down, delete its project at [vercel.com/dashboard](https://vercel.com/dashboard). For a single HTML file the
  script names the deployed folder after the file, in lower case with every character other than letters, digits, `.`, `_` and
  `-` turned into a hyphen, a run of hyphens made one, hyphens at either end dropped and the name cut at 100 characters
  (`My Deck.html` gives `my-deck`, `(draft) Q4 Review.html` gives `draft-q4-review`), and its closing message says which
  project to delete.

## Before you export a PDF

Unless you give `out.pdf`, the PDF is saved next to the deck with the deck's name (`deck.html` gives `deck.pdf`), and a file of
that name is replaced.

While `export-pdf.sh` runs, it serves the deck's folder from a small web server that listens on every network interface and
does not block `..` in request paths. Another device that can reach your computer could read files outside the folder
during the export. Run it only on a network you trust.

## Network use

The bundled templates load their fonts from Google Fonts or Fontshare, so a deck opened offline falls back to other fonts. A few
templates also load a Chinese font from `cdn.jsdelivr.net` (the `cn-fontsource-*` packages: seven templates link one) or from
`chinese-fonts-cdn.deno.dev` (two templates). Whoever opens such a deck contacts those hosts too.
