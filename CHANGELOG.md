# Changelog

## Unreleased

Scripts only: no skill or plugin changed, and the files in `dist/` are still the 1.0.0 build.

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

## 1.0.0 (2026-11-26)

- First release: 15 plugins and the all-in-one `website-dev-skills` bundle, 343 skills in total.
- All plugins renamed to the `website-dev-` scheme, with credits, licenses and NOTICE files.
- Skill descriptions fixed to pass Claude's plugin validator (max 1024 characters, no angle brackets, valid YAML).
- Marketplace file for Claude Code and claude.ai (Customize > Plugins > Add marketplace).
- Install scripts for macOS, Linux, WSL and Windows; Python validator and builder.
