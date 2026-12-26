# website-dev-ui-polish: what it runs and writes

11 skills by Julien Thibeaut (ibelick), packaged from [ibelick/ui-skills](https://github.com/ibelick/ui-skills). The
plugin ships no scripts: everything below is something a skill asks Claude to run or create in your project.

## Commands that download from npm

Both use `npx`, so they need Node.js and network access, and they take the current release (no version is pinned).

| Skill | What it runs |
|---|---|
| `ui-skills-root` | `npx ui-skills start`, `categories`, `list --category <name>` and `get <slug>`. |
| `create-design-md` | `npx @google/design.md spec`, to read the installed specification before it writes theme modes; then `lint`, `export` and, when updating a file, `diff`, to check the `DESIGN.md` it wrote. The export is only inspected; the skill tells Claude not to keep it. |

`ui-skills-root` is a router: its description says "use before UI-related work", so Claude can pick it up on its own.
The skills it fetches with `npx ui-skills get` come from the UI Skills registry at that moment. They are not the copies
in this plugin and were not reviewed as part of this package. Turn the skill off, or tell Claude not to use the CLI, if
you only want what is installed here.

## What gets written

| Skill | Files |
|---|---|
| `create-design-md` | Only `DESIGN.md` (at the root of the product, or in the workspace when you give it a URL). |
| `improve-ui` | Plans under `design-plans/`; it does not edit product source. |
| `component-canvas`, `create-canvas` | A canvas route or page added to your project. |
| `baseline-ui`, `fixing-accessibility`, `fixing-metadata`, `fixing-motion-performance` | Edits to the UI code they review. |

## What some skills need

- `create-design-md` in URL mode needs a browser that renders the page. Without one it asks for screenshots or source
  files.
- `photographing-software` renders a device and room in 3D, usually three.js in a headless browser. It does not assume
  either is available and asks before adding a dependency. It also tells Claude to download a 4k 360° room photo (an HDRI) from
  Poly Haven (`api.polyhaven.com`, CC0) to light the scene, and suggests Poly Haven's textures for the desk, so it needs network
  access. If no HDRI can be downloaded, the skill says to tell you and ask, not to invent a backdrop.
- `device-frames` assumes no frame library or browser; it uses the screenshot, recording or page you give it.
