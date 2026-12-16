# Adding or changing a plugin

Everything the build writes (each plugin's `.claude-plugin/plugin.json`, `README.md` and `NOTICE.md`, the marketplace file,
`catalog.json`, `docs/SKILLS.md`, the main `README.md` and `dist/`) comes from two inputs: the folders under `plugins/` and
`scripts/plugins.json`. Change those, then run the build. A hand edit to a written file is lost on the next build.

## Add a plugin

1. Make `plugins/website-dev-<short-name>/` with a `LICENSE` file and one folder per skill under `skills/`, each holding a
   `SKILL.md`. Any other `LICENSE*` file in the plugin folder is copied into the bundle's `licenses/` folder too. A plugin may
   have no skills (the shadcn connector has none); `website-dev-shadcn-mcp` is also the one plugin allowed to have no `LICENSE`.
2. Add an entry to `scripts/plugins.json`. Each entry needs `name`, `title`, `author`, `license`, `upstream`, `best_for`,
   `category` and `samples` (a list of example prompts). `note` is optional: it is shown in the plugin's README and in the
   main README's Requirements list. The first word of `license` is the licence written to `plugin.json`. `upstream` is
   `owner/repo`, or several joined with ` + `; each becomes a GitHub link.
3. Add the short name (the plugin name without `website-dev-`) to `ALL` in `scripts/install-claude-code.sh` and to `$All` in
   `scripts/install-claude-code.ps1`. `--check` fails when either list differs from `plugins.json`.
4. Run `python3 scripts/build.py --check`, fix what it reports, then `python3 scripts/build.py`.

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
- "Out of date" (`--check` only): the generated files that the next build would change. `--check` writes nothing.
