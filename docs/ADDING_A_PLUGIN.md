# Adding or changing a plugin

Everything the build writes (each plugin's `.claude-plugin/plugin.json`, `README.md` and `NOTICE.md`, the marketplace file,
`catalog.json`, `docs/SKILLS.md`, the main `README.md` and `dist/`) comes from two inputs: the folders under `plugins/` and
`scripts/plugins.json`. Change those, then run the build. A hand edit to a written file is lost on the next build.

## Add a plugin

1. Make `plugins/website-dev-<short-name>/` with a `LICENSE` file and one folder per skill under `skills/`, each holding a
   `SKILL.md`. Any other `LICENSE*` file in the plugin folder is copied into the bundle's `licenses/` folder too. A plugin may
   have no skills (the shadcn connector has none); `website-dev-shadcn-mcp` is also the one plugin allowed to have no `LICENSE`.
2. Add an entry to `scripts/plugins.json`. Each entry needs `name`, `title`, `author`, `license`, `upstream`, `best_for`,
   `category` and `samples` (a list of example prompts). Every one but `samples` is text that may not be blank, and `--check`
   names a missing, blank or non-text value. `name` must be kebab-case (lowercase letters, digits and single hyphens): `--check`
   refuses a space, a capital letter or an underscore, which `claude plugin validate` refuses or warns about. `samples` needs at least one prompt and no prompt may be blank; `--check` names it
   too. `author`, `license`, `upstream` and `best_for` go into table cells in the README, so
   they may not hold a `|` or a line break. `note` is optional, and must be text when given: it is shown in the plugin's README
   and in the main README's Requirements list. The first word of `license` is the licence written to `plugin.json`. `upstream` is
   `owner/repo`, or several joined with ` + `; each becomes a GitHub link. `best_for` must end with a full stop: `plugin.json`'s
   description puts "Packaged by ..." straight after it, and `--check` does not test for the stop (all 15 entries have one).
3. Add the short name (the plugin name without `website-dev-`) to `ALL` in `scripts/install-claude-code.sh` and to `$All` in
   `scripts/install-claude-code.ps1`. `--check` fails when either list differs from `plugins.json`.
4. Add a row to the table in `THIRD_PARTY_NOTICES.md`: the plugin name, its original author, the source link and the
   licence, in four cells with no `|` inside them. The table is typed by hand and `--check` does not look at it, but
   `python3 -B -m unittest discover -s scripts` fails when a plugin has no row or when the author, or the first word of the
   licence, differs from `plugins.json`. Change the row too when you re-credit a plugin there.
5. Run `python3 scripts/build.py --check`, fix what it reports, then `python3 scripts/build.py`.
6. If the plugin runs scripts, declares hooks, calls an outside service, spends money or can publish anything, add a page
   for it in [`docs/plugins/`](plugins/README.md) and a row in that folder's index. These pages are written by hand: the
   build does not make or check them. Look for `hooks:` and `allowed-tools:` in each `SKILL.md`'s frontmatter as well as
   for script files. A plugin that needs no page still has to be named in the "Plugins without a page" section of that
   index: `python3 -B -m unittest discover -s scripts` fails when a plugin is in neither the table nor that section.

If a plugin's `title` quotes a skill count, as `Meng To Collection (223 skills)` does, that number is typed by hand: a test
fails when it no longer matches the plugin's folder.

## What a `SKILL.md` must have

The frontmatter sits between two `---` lines at the top of the file.

- `name`: the same as the skill's folder; lowercase letters, digits and hyphens, at most 64; not containing `anthropic` or
  `claude`. Skill names must also be unique across all plugins, because the bundle puts every skill in one folder.
- `description`: present, at most 1024 characters, no `<` or `>`.
- `disable-model-invocation: true` (optional): Claude never starts the skill on its own. The tables mark it *run by name*.

The skill tables in the READMEs show only the first sentence of each description (cut at 150 characters in the main README
and 170 in a plugin's README); `docs/SKILLS.md` and `catalog.json` carry the whole description.

## What the build reports without failing

- "Not built": a folder under `plugins/` that `plugins.json` does not list. It is not in the marketplace, `dist/` or the install scripts.
- "Not a skill": a folder under a plugin's `skills/` without a `SKILL.md`. It is not validated or bundled, but it still ships in its plugin's `.plugin` file.
- "Out of date" (`--check` only): the generated files that the next build would change, except `README.md` and `dist/`.
  The README needs `dist/` for the size of the bundle, so `--check` does not compare it: after an edit to `scripts/readme.py`
  or to anything the README quotes, run the build (`python3 -B -m unittest discover -s scripts` fails while `README.md` is
  stale). `--check` writes nothing.

## The settings at the top of `scripts/plugins.json`

Next to `plugins`, the file has five keys. The build stops with a message naming the file if one is missing.

- `repo`: `owner/name` of this GitHub repository. It is the `homepage` and `repository` of every `plugin.json`, the link in each
  plugin's README and NOTICE, the `repository` in `catalog.json`, and the install commands and download links in `README.md`.
- `marketplace`: the marketplace's name in `.claude-plugin/marketplace.json`, and the `@name` in `claude plugin install
  website-dev-gsap@name`.
- `bundle`: the name of the all-in-one plugin, built as `dist/<bundle>.plugin`. It has no folder under `plugins/` and is not in
  the marketplace.
- `version`: written into every plugin's `plugin.json`, each plugin entry in the marketplace file, `catalog.json` and the
  bundle's manifest. Changing it makes `--check` report 17 out-of-date files (it names the first six), and the `.plugin`
  files in `dist/` carry the old `plugin.json` until the build is run.
- `packager`: the "Packaged by" credit in each plugin's description and NOTICE, in the marketplace description and as the
  bundle's author.

`scripts/install-claude-code.sh` and `.ps1` have the repository and marketplace names typed in at the top. `--check` compares
only their plugin lists, so after changing `repo` or `marketplace` edit both scripts too (`scripts/test_install.py` fails when
either script disagrees).

Two more places name the owner and do not read `plugins.json`: the marketplace's `owner` (name and profile link, typed in
`marketplace_json()` in `scripts/build.py`) and the credit lines at the top and bottom of `README.md` (typed in
`write_readme()` in `scripts/readme.py`). A fork that changes `repo` and `packager` still has to edit both, or its marketplace
and README keep crediting the original owner.

## A connector, and what NOTICE.md says

A plugin without skills keeps its MCP server definition in a `.mcp.json` file at the plugin root, as `website-dev-shadcn-mcp`
does. The build does not read, write or check that file; it only ships it inside the plugin's `.plugin` file. The all-in-one
bundle holds skills only, so a connector is never in it.

Each plugin's `NOTICE.md` is written by `plugin_meta()` in `scripts/build.py`. Its "Changes made while packaging" list is the
same for every plugin (renamed, descriptions shortened and angle brackets removed with "skill instructions unchanged", repository
files left out), plus one more line each for `website-dev-mengto-collection` and `website-dev-interface-guidelines` that is typed
into that function. If you change a plugin in some other way, such as editing a skill's instructions or removing files, add a
line for it there: a hand edit to a `NOTICE.md` is lost on the next build.
