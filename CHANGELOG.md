# Changelog

## Unreleased

Scripts, README, docs and one new `.gitattributes` only: no skill or plugin changed, and the files in `dist/` are still the 1.0.0 build.

- New pages in [`docs/plugins/`](docs/plugins/README.md) say what nine plugins run, need, write and publish before you
  install them: `website-dev-21st`, `website-dev-design-taste`, `website-dev-dimensional-drawing`,
  `website-dev-frontend-slides`, `website-dev-mengto-collection`, `website-dev-motion-design`, `website-dev-oil-ui`,
  `website-dev-stageshow` and `website-dev-ui-polish`. `docs/ADDING_A_PLUGIN.md` says when a new plugin needs one.
- `docs/plugins/website-dev-21st.md` says that the `21st-ui` skill's "plugin configuration (variable `API_KEY_21ST`)" does not
  exist in this plugin (no options, no MCP server) and where the key goes instead.
- The README's Requirements list and repository layout link to `docs/plugins/`; nothing in the README pointed at those
  pages before.
- `install-claude-code.sh` stops with the usage when it is given an empty plugin name, such as an unset variable in quotes.
  It used to install every plugin. An empty name among good ones (`gsap "$PLUGIN"`) stops it too; it used to drop that name
  and install the rest without a word.
- `install-claude-code.sh` updates the marketplace on every run. It ran `claude plugin marketplace update` only when
  `marketplace add` failed, but Claude Code 2.1.358 exits 0 from `add` when the marketplace is already added ("already on
  disk") without fetching anything, so the update never ran. `install-claude-code.ps1` has the same add-then-fall-back
  shape and is unchanged: it could not be run here.
- `build.py --check` fails when a plugin's `samples` is not a list of text. A single string passed, and the build wrote one
  README bullet for each letter.
- `build.py --check` fails when a plugin's `samples` is an empty list or holds a blank prompt. `"samples": []` left the
  plugin's "Try these prompts" with nothing under it, and `""` wrote an empty bullet.
- `build.py --check` names the problem when `plugins` in `plugins.json` is not a list, when an entry is not an object
  (a string or `null`) or when a name, title, author, licence, upstream, category or best_for is not text. These used to end
  in a Python traceback that did not mention `plugins.json`.
- Two new tests in `scripts/test_build.py`: one fails while `README.md` is not what `scripts/readme.py` writes now (`--check`
  does not compare the README, which needs `dist/` for the bundle's size), the other when a repository linked in
  `THIRD_PARTY_NOTICES.md` is not the upstream `scripts/plugins.json` credits.
- A new test in `scripts/test_readme.py` fails when a skill points (`../choreograph/SKILL.md`) to another skill folder of its
  plugin that README Option 4 does not tell people to copy too. It finds six such folders today, four in
  `website-dev-emil-motion` and two in `website-dev-mengto-collection`, and the README names all of them.
- `docs/ADDING_A_PLUGIN.md` has a step for the hand-typed `THIRD_PARTY_NOTICES.md` row, and says that "Out of date" does not
  cover `README.md` or `dist/`; the README's `--check` line says so too.
- The README's Option 3 says that the one-line `/plugin install` is typed into the Claude Code prompt, not into the shell
  (it sat in a `bash` block beside shell commands).
- The README's FAQ on whether the skills slow Claude down says that every installed skill's description is in every session, so
  the cost grows with the plugins installed, and points to `claude plugin details <plugin>@<marketplace>` for an estimate.
- The README's FAQ says how to update an installed plugin in Claude Code (`claude plugin marketplace update` refreshes the
  list, `claude plugin update <plugin>@<marketplace>` updates the plugin) and has a new entry on turning a plugin off or
  removing it (`claude plugin disable`, `claude plugin uninstall`).
- The README's "Rebuild or contribute" section says what `--check` validates, how to run the tests
  (`python3 -m unittest discover -s scripts`) and which files the build writes (a hand edit to them is lost on the next
  build), and lists `scripts/readme.py` and the four test files in the repository layout. It no longer calls
  `scripts/test_build.py` "standard library only" (it needs PyYAML, like `build.py`) and links the new
  `docs/ADDING_A_PLUGIN.md`, which explains what a plugin folder, its `plugins.json` entry and a `SKILL.md` need, and what
  the `repo`, `marketplace`, `bundle`, `version` and `packager` settings in `plugins.json` change.
- `docs/SKILLS.md` says at the top what "(run by name only)" means (Claude never starts that skill on its own) and that a
  plugin without skills, the shadcn connector, has no section there.
- The main README's skill tables no longer cut a description at "vs.", "e.g." or "i.e." (`ux-settings` and `ux-tooltips` ended
  mid-clause). The skill tables in each plugin's own README, which `build.py` writes, still do (the same two
  rows in `website-dev-ux-product`): fixing that changes the plugin READMEs and `dist/`, so it waits for a release.
- `install-claude-code.sh` accepts full plugin names (`website-dev-gsap`) as well as short ones (`gsap`), and checks
  every name before it installs anything.
- `install-claude-code.sh` says which step failed (the marketplace, or the plugin it was installing) and exits 1,
  instead of ending on the claude command's own error with no hint of how far it got.
- `install-claude-code.sh --help` (or `-h`) prints the usage and the plugin names and exits 0, instead of failing with
  "Unknown plugin: --help" (or, without Claude Code installed, with "Claude Code is not installed"). An unknown name is
  reported as typed, so `website-dev-nope` is no longer shown as `nope`.
- `build.py --help` prints the usage, and an unknown argument (such as a mistyped `--chek`) stops with an error instead
  of running a full rebuild.
- `build.py --help` lists the build steps in the order they run: it validates everything and stops on a problem before
  it writes any file (it listed the validation after the plugin files were written).
- `build.py` reports a `SKILL.md` with broken YAML frontmatter as a validation error naming the plugin, the skill, the
  line and the column, instead of stopping with a traceback.
- `build.py --check` reports a plugin in `scripts/plugins.json` that lacks a key the build reads (such as `category` or
  `samples`), instead of passing and leaving the build to stop with a `KeyError`.
- `build.py` names `scripts/plugins.json` when it is not valid JSON (with the line and column) or lacks a top-level key
  such as `version`, instead of stopping with a traceback.
- `build.py --check` fails when the plugin list in `install-claude-code.sh` or `install-claude-code.ps1` does not match
  `scripts/plugins.json`, so a new plugin cannot be left out of "install all".
- `build.py --check` names the generated files that are out of date with the skills and `scripts/plugins.json` (each
  plugin's README.md, NOTICE.md and plugin.json, the marketplace file, catalog.json, docs/SKILLS.md), so an edit that
  passes validation also shows which files still need a rebuild. It reports them without failing.
- `build.py --check` fails when a plugin is listed twice in `scripts/plugins.json`. A repeated plugin without skills
  passed as one more plugin, and a repeated one with skills was blamed on "skill names repeat across plugins".
- `build.py` names the folders under `plugins/` that it skips: a plugin folder that `scripts/plugins.json` does not list
  (never built, put in the marketplace or installed), and a folder in a plugin's `skills/` without a `SKILL.md` (not
  validated, not loaded by Claude and not copied into the bundle). It reports them without failing.
- `build.py --check` names an install script that is missing or unreadable (`scripts/install-claude-code.ps1: cannot be read (No such file or directory)`), instead of ending in a `FileNotFoundError` traceback.
- `build.py --check` fails when `LICENSE` or `THIRD_PARTY_NOTICES.md` is missing from the repository root. The all-in-one
  bundle copies both, and a missing one used to pass `--check` and stop the build with a traceback after it had started
  writing.
- `build.py` reports a `SKILL.md` that is not UTF-8 text (for example one saved as Windows-1252) as a validation error
  naming the plugin and skill, instead of stopping with a `UnicodeDecodeError`.
- `build.py --check` reports a missing or blank `name:` as "name is missing" (a bare `name:` was checked as the text
  "None"), a blank `description:` as missing, and a description that is not text (a list, a number) as an error instead of
  passing it into the catalog as `str()` of it.
- `install-claude-code.sh` installs a plugin once when its name is given twice, and reports a name such as `'*'` as typed
  instead of expanding it to the files in the current folder.
- `python3 scripts/readme.py` run on its own stops with a message that it has no command line (it only defines
  `write_readme()`, which `build.py` calls at the end of a full build) and exits 1. It used to do nothing and exit 0, so
  `README.md` looked regenerated when it was not.
- `build.py` names `scripts/plugins.json` when its top level is not one object (`null` or a number was a `TypeError`),
  when `repo`, `marketplace`, `bundle`, `version` or `packager` is empty or not text (a number or `null` passed, and the
  build would have written `https://github.com/5` or `None` into every generated file), and when `repo` is not
  `owner/name`. A `plugins.json` that is not UTF-8 is reported like invalid JSON.
- `build.py --check` fails when a plugin's `author`, `license`, `upstream` or `best_for` holds a `|` or a line break:
  `readme.py` writes those four into table cells unescaped, so a pipe split a row and a line break ended it. None of the
  15 plugins has either, so nothing generated changes.
- `build.py` no longer stops with `IsADirectoryError` when a plugin keeps its licence texts in a `LICENSES/` folder: the
  bundle step copied every name that starts with `LICENSE` as a file. Only files are copied now, so `LICENSE` and
  `LICENSE-*` go to the bundle's `licenses/` folder as before.
- New `.gitattributes` keeps `*.sh` on LF line endings, so a Windows checkout (Git for Windows uses CRLF by default)
  cannot break `install-claude-code.sh`, which bash stops on at its first function. All 29 tracked shell scripts are
  already LF, so no file changes.
- Seven more pages in [`docs/plugins/`](docs/plugins/README.md) say what the scripts do that the page left out:
  `website-dev-design-taste` (baking the fx-map section posts the place's coordinates to the public Overpass server),
  `website-dev-ui-polish` (photographing-software downloads a 4k HDRI from Poly Haven), `website-dev-stageshow` (the
  files its scripts write), `website-dev-oil-ui` (what `curate-media.mjs` queries and writes, and its size cap),
  `website-dev-motion-design` (the Creator MCP command uses `--scope user`), `website-dev-frontend-slides` (the two
  Chinese-font hosts) and `website-dev-mengto-collection` (the paid-services table also lists HeyGen, ElevenLabs and
  RunPod). The index page says that 59 `website-dev-ux-product` skill files cite `docs/orchestration-policy.md`, which
  the plugin does not ship.
- `build.py --check` names an install script that is not UTF-8 text (a `.ps1` saved as UTF-16 by a Windows editor ended in
  a `UnicodeDecodeError` traceback; it now says `is not UTF-8 text` with the byte, and to save it as UTF-8). A generated
  file that is not UTF-8 (a stray Windows-1252 byte in `docs/SKILLS.md`) is listed as out of date, as a missing one is.
- `build.py` tells a `SKILL.md` that starts with a byte order mark (BOM) to save it as UTF-8 without one. The BOM hides the
  opening `---`, and the file used to be reported as having "no valid YAML frontmatter".
- The README's Option 4 (copying a skill by hand) names the neighbouring skill folders that a copied skill points to:
  `emil-motion` (`choreograph`, `pick-ui-library`, `animation-performance`, `review-animations`) and `mengto-collection`
  (`3d-ultra-realistic-water`, `no-ai-design-slop`). Its repository layout lists `CHANGELOG.md` and `docs/recaps/`. All of
  this comes from `scripts/readme.py`, and three new tests in `scripts/test_build.py` keep it there (the last one fails
  while a folder under `docs/` is missing from the layout).
- Three more pages in [`docs/plugins/`](docs/plugins/README.md): the index page says that the all-in-one bundle holds skills
  only and leaves out the shadcn connector (install `website-dev-shadcn-mcp` on its own), that the shadcn connector runs
  `npx shadcn@latest`, which pins no version, and that `improve-animations` writes plan files into the project;
  `website-dev-mengto-collection` lists the demo pages and scripts that load three.js from unpkg.com or cdn.jsdelivr.net and
  fonts from Google Fonts; `website-dev-dimensional-drawing` says that the film renderer's `player.html` asks Google Fonts
  for Arimo and falls back to Helvetica or Arial offline.
- `scripts/test_build.py` has a test that runs `build.py --check` on the repository itself and fails while a generated file
  is out of date (the README already had its own test, since `--check` leaves it out), and tests for `first_sentence`'s
  default length of 170 characters, for the exact text of the unreadable-script error and for a `--check` with exactly six
  out-of-date files (no "and 0 more"). The tests of the bad-name, reserved-word, description-length, BOM, "Not built" and
  "Not a skill" messages now match the whole message, not a word of it.
- `build.py --check` fails when a plugin's `name`, `title`, `author`, `license`, `upstream`, `best_for` or `category` in
  `scripts/plugins.json` is blank, and when its optional `note` is not text. A blank author passed, and the build wrote an empty
  "Original author:" line and `"author": {"name": ""}` into the plugin's README and `plugin.json`; a `note` that was a list or a
  number was printed as its Python text. None of the 15 plugins has either, so nothing generated changes.
- Four more pages in [`docs/plugins/`](docs/plugins/README.md) say more about what a script does: `website-dev-design-taste` (the Stop hook only
  checks local pages, and always lets Claude finish after a set number of blocks, after 24 idle hours or once its rounds are used
  up), `website-dev-frontend-slides` (where `export-pdf.sh` saves the PDF, and how `deploy.sh` names the Vercel project),
  `website-dev-oil-ui` (`build_explorer.py` needs Python 3.10 or later and says where its page goes) and `website-dev-stageshow`
  (`layout.mjs` and `jumps.mjs` need the same browser as `film.mjs`; `class-clash.mjs` needs postcss and writes nothing).
- Three more tests in `scripts/test_build_main.py`: the all-in-one bundle's `plugin.json` and `README.md` name it and count the
  skills it holds, a build replaces `dist/` (the archive of a plugin dropped from `plugins.json` does not stay), and `build.py`
  hands the README writer the totals and writes the README after the bundle is zipped. `scripts/readme.py` has type hints for
  `write_readme`, so `mypy --strict` passes on `build.py` and `readme.py`.
- More script detail in two [`docs/plugins/`](docs/plugins/README.md) pages: `website-dev-mengto-collection` (`browser-video-recording`
  needs Pillow and `ffprobe` and has a `screencapture` fallback the skill says never to rely on; `game-dev-combat-animation`'s
  `install.sh` only works in a Thornvigil checkout; `digital-twin`'s Higgsfield batch script) and `website-dev-21st` (a published
  component can be made private again with `21st edit`; catalog review has `withdraw`, `resubmit` and `remove-from-catalog`).
  The README test for Option 4 says what is missing from `README.md` when that section is renamed, and the `build.py` docstring
  (printed by `--help`) lists everything step 2 validates.
- `build.py --check` fails when a plugin in `scripts/plugins.json` does not have a `website-dev-` name (both install scripts put
  that prefix in front of every name, so they would ask for a plugin that does not exist), has a key the build does not read
  (`notes` for `note` was dropped without a word), or has a text value that starts or ends with a space or line break
  (`"license": " MIT"` was written as an empty licence in `plugin.json`). Each message names the plugin. None of the 15 plugins
  has any of them, so nothing generated changes. A plugin's README now links an `upstream` piece only when its first word is
  `owner/name`, the rule the credits table in `README.md` already used (it linked `Some` for "Some Org (see a/b)").
- Tests added to `scripts/test_build.py`, `test_build_main.py` and `test_install.py`: a non-UTF-8 `.sh` (not only a `.ps1`), a
  numeric skill `name`, a build folder left by an interrupted build, a seventh out-of-date file, non-ASCII text in
  `plugin.json`, `marketplace.json` and the bundle's manifest, the installer's usage and progress lines, and a `HandWrittenDocs`
  class: each page in `docs/plugins/` belongs to a plugin, the index names every plugin once, and every relative link and
  `#anchor` in `CHANGELOG.md`, `docs/ADDING_A_PLUGIN.md` and the plugin pages resolves. All the test files now pass
  `mypy --strict`, so `python3 -m mypy --strict scripts` reports nothing once `types-PyYAML` is installed or with
  `--ignore-missing-imports`; with neither, mypy stops at `import yaml`.
- `docs/ADDING_A_PLUGIN.md` names the two places that type the owner and do not read `plugins.json` (the marketplace `owner` in
  `build.py`, the credit lines in `readme.py`); the README layout says `test_build_main.py` needs PyYAML.
- Three more additions to the hand-written docs. The [`docs/plugins/`](docs/plugins/README.md) index says that two more
  `website-dev-emil-motion` skills add files to your project: `prototype` (a `/prototypes/<slug>` route or one standalone HTML
  file, deleted once you pick a winner unless you ask to keep it) and `break-ui` (a worst-case data fixture it keeps, and a
  dev-only `?data=worst` switch). The `website-dev-mengto-collection` page has a section on links to files the plugin does not
  ship: the `demo/` folders, demo videos and preview images were left out of the download, yet 45 of its 223 skills link
  `demo/index.html` and 14 link `demo/PROMPT.md`. `docs/ADDING_A_PLUGIN.md` says that a plugin that needs no page must be named
  in the index's "Plugins without a page" section, or `python3 -B -m unittest discover -s scripts` fails.
- `build.py --check` reports a frontmatter date that does not exist (`updated: 2025-02-30`) as a validation problem that names the
  plugin and skill; it used to stop with a traceback. A control character pasted into a SKILL.md (a stray `\x07`) is reported on
  one line with its line and column; it used to print two lines with a character offset into the frontmatter.
- `install-claude-code.sh` says "Nothing was installed" when the first plugin fails; it said "Plugins before it are installed"
  even then. The `website-dev-frontend-slides` page gives the whole project-name rule of its `deploy.sh` (runs of hyphens
  collapse, hyphens at the ends go, the name is cut at 100 characters), and `docs/ADDING_A_PLUGIN.md` says that `best_for` must
  end with a full stop, because `plugin.json`'s description puts "Packaged by ..." straight after it.
- The README's Option 4 also names `html-explainer-video` (for `making-of-film`, which runs its `words.py`) and
  `long-video-to-short` (for `room-short-9x16`, which builds on its scripts) among the folders to copy together.
- `build.py --check` fails when a plugin's `name` is not kebab-case (lowercase letters, digits and single hyphens, like
  `website-dev-gsap`), and when its `best_for` does not end in `.`, `!` or `?`. `claude plugin validate` only warns about a
  capital, an underscore or a stray hyphen in a name, and a `best_for` without one put "Packaged by ..." straight after an
  unfinished sentence in `plugin.json`'s description. All 15 plugins pass. `docs/ADDING_A_PLUGIN.md` says so.
- `docs/plugins/website-dev-mengto-collection.md` says that `html-reel`'s `preview-reel.mjs` downloads each sound effect given by
  `id` from `fil.design` into a temporary folder; the page named that host but not this download.
- A test fails when the skill count a `docs/plugins/` page opens with ("8 skills", "223 skills") is not the plugin's.

## 1.0.0 (2026-11-26)

- First release: 15 plugins and the all-in-one `website-dev-skills` bundle, 343 skills in total.
- All plugins renamed to the `website-dev-` scheme, with credits, licenses and NOTICE files.
- Skill descriptions fixed to pass Claude's plugin validator (max 1024 characters, no angle brackets, valid YAML).
- Marketplace file for Claude Code and claude.ai (Customize > Plugins > Add marketplace).
- Install scripts for macOS, Linux, WSL and Windows; Python validator and builder.
