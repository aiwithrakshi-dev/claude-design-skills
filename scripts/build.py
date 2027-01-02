#!/usr/bin/env python3
"""Build website-dev-skills.

What this does, in order:
  1. Reads scripts/plugins.json (the list of plugins, credits and sample prompts).
  2. Validates plugins.json (each plugin entry's keys and values), the plugin lists in the install scripts, the LICENSE and
     THIRD_PARTY_NOTICES.md files the bundle copies, each plugin's folder and LICENSE (the shadcn connector needs none) and
     every SKILL.md (name, description length, no angle brackets, names unique across plugins). If anything fails it prints
     the problems and stops before it writes a file.
  3. Writes each plugin's .claude-plugin/plugin.json, README.md and NOTICE.md.
  4. Builds the all-in-one bundle (website-dev-skills) from every plugin's skills.
  5. Writes .claude-plugin/marketplace.json, catalog.json and docs/SKILLS.md.
  6. Zips every plugin and the bundle into dist/*.plugin (ready for Customize > Plugins > Upload).
  7. Writes README.md (scripts/readme.py), which needs dist/<bundle>.plugin for the size in its download table.

Usage:
  python3 scripts/build.py            # build everything
  python3 scripts/build.py --check    # steps 1-2, then name the generated files that are out of date; change nothing

Needs Python 3.9+ and PyYAML (pip install pyyaml).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import zipfile
from typing import Any, NoReturn

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install pyyaml")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# One skill as skills_of returns it: name, description, manual and path. The per-plugin lists of them are keyed by plugin name.
Skill = dict[str, Any]
PerPlugin = dict[str, list[Skill]]


def load_config(path: str) -> dict[str, Any]:
    """scripts/plugins.json. A typo in it used to end in a JSON or KeyError traceback that did not name the file. It must hold one
    object with its six keys, and repo (owner/name), marketplace, bundle, version and packager must be text that is not empty: a
    number or null there used to pass, and the build then wrote "https://github.com/5" or "None" into every generated file."""
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as err:
        sys.exit(f"scripts/plugins.json is not valid JSON: {err}")
    if not isinstance(cfg, dict):
        sys.exit("scripts/plugins.json must hold one JSON object with repo, marketplace, bundle, version, packager and plugins")
    missing = [k for k in ("repo", "marketplace", "bundle", "version", "packager", "plugins") if k not in cfg]
    if missing:
        sys.exit(f"scripts/plugins.json has no {', '.join(missing)}")
    not_text = [k for k in ("repo", "marketplace", "bundle", "version", "packager") if not (isinstance(cfg[k], str) and cfg[k].strip())]
    if not_text:
        sys.exit(f"scripts/plugins.json: {', '.join(not_text)} must be text that is not empty")
    if not re.fullmatch(r"[^/\s]+/[^/\s]+", cfg["repo"]):
        sys.exit(f'scripts/plugins.json: repo must be "owner/name" as on github.com, not {cfg["repo"]!r}')
    return cfg


CFG = load_config(os.path.join(ROOT, "scripts", "plugins.json"))
REPO = CFG["repo"]
REPO_URL = f"https://github.com/{REPO}"
MARKET = CFG["marketplace"]
BUNDLE = CFG["bundle"]
VERSION = CFG["version"]
PLUGINS_DIR = os.path.join(ROOT, "plugins")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
CHECK_ONLY = "--check" in sys.argv

NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
FM_RE = re.compile(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.S)


def read_skill(path: str) -> tuple[Any, str]:
    """Split a SKILL.md into (frontmatter, body). The frontmatter is None when the file has no `---` block (`---` directly
    over `---`, with no line between, is not seen as a block), {} when the block parses to nothing (blank lines, only a
    comment, null, [] or 0), and whatever the YAML parsed to otherwise (validate_skill checks it is a dict). Broken YAML
    raises yaml.YAMLError, as does a date that does not exist (2025-02-30: PyYAML's ValueError is turned into one) and a control
    character (its message names the line and column); the callers report it."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = FM_RE.match(text)
    if not m:
        return None, text
    try:
        fm = yaml.safe_load(m.group(1))
    except ValueError as err:   # a date that does not exist (2025-02-30) is a plain ValueError from PyYAML's timestamp reader, not a YAMLError
        raise yaml.YAMLError(f"a date that does not exist ({err})") from err
    except yaml.reader.ReaderError as err:   # a control character: PyYAML gives a character offset, not a mark, and a two-line message
        before = m.group(1)[: err.position]
        line, column = before.count("\n") + 2, len(before) - before.rfind("\n")
        raise yaml.YAMLError(f"{err.reason}, character #x{err.character:04X} (line {line}, column {column})") from err
    return fm or {}, text[m.end():]


def yaml_problem(err: Exception) -> str:
    """One line for a YAML error: what is wrong and where in SKILL.md (the frontmatter starts on line 2)."""
    mark = getattr(err, "problem_mark", None)
    where = f" (line {mark.line + 2}, column {mark.column + 1})" if mark else ""
    return f"{getattr(err, 'problem', None) or err}{where}"


def validate_skill(plugin: str, folder: str, path: str) -> list[str]:
    """The problems with one SKILL.md as a list of messages (empty when it is fine): a name that is not lowercase
    letters, digits and hyphens (max 64), differs from its folder or contains "anthropic" or "claude" (a missing name is
    reported as missing, not checked), and a description that is missing or blank, is not text, is over 1024 characters or
    has < or >. Missing or broken frontmatter gives one message (a file that starts with a byte order mark has its own)."""
    errors = []
    try:
        fm, _ = read_skill(path)
    except yaml.YAMLError as err:
        return [f"{plugin}/{folder}: SKILL.md frontmatter is not valid YAML: {yaml_problem(err)}"]
    except UnicodeDecodeError as err:
        return [f"{plugin}/{folder}: SKILL.md is not UTF-8 text ({err.reason} at byte {err.start}); save it as UTF-8"]
    if not isinstance(fm, dict):
        with open(path, "rb") as f:
            if f.read(3) == b"\xef\xbb\xbf":   # the BOM hides the opening --- from FM_RE, which looks like "no frontmatter"
                return [f"{plugin}/{folder}: SKILL.md starts with a byte order mark (BOM), so its frontmatter is not found; save it as UTF-8 without a BOM"]
        return [f"{plugin}/{folder}: SKILL.md has no valid YAML frontmatter"]
    name = fm.get("name")
    desc = fm.get("description")
    if name is None or not str(name).strip():  # a bare `name:` is None, not the text "None"
        errors.append(f"{plugin}/{folder}: name is missing")
    else:
        name = str(name)
        if not NAME_RE.match(name):
            errors.append(f"{plugin}/{folder}: name '{name}' must be lowercase letters, digits and hyphens (max 64)")
        if name != folder:
            errors.append(f"{plugin}/{folder}: name '{name}' must match its folder name")
        if re.search(r"anthropic|claude", name):
            errors.append(f"{plugin}/{folder}: name may not contain a reserved word")
    if not desc or not str(desc).strip():
        errors.append(f"{plugin}/{folder}: description is missing")
    elif not isinstance(desc, str):
        errors.append(f"{plugin}/{folder}: description must be text, but it parsed as {type(desc).__name__}")
    else:
        if len(desc) > 1024:
            errors.append(f"{plugin}/{folder}: description is {len(desc)} characters (max 1024)")
        if "<" in desc or ">" in desc:
            errors.append(f"{plugin}/{folder}: description cannot contain XML tags or angle brackets")
    return errors


def skills_of(plugin_dir: str) -> list[Skill]:
    """The skills of one plugin, in folder order, as dicts: name (the folder name), description (whitespace collapsed),
    manual (True when the frontmatter sets disable-model-invocation) and path to its SKILL.md. A folder without a
    SKILL.md is not listed (left_out names it); broken frontmatter, or a file that is not UTF-8, gives an empty description
    (validate_skill reports it)."""
    sdir = os.path.join(plugin_dir, "skills")
    if not os.path.isdir(sdir):
        return []
    out = []
    for folder in sorted(os.listdir(sdir)):
        p = os.path.join(sdir, folder, "SKILL.md")
        if os.path.isfile(p):
            try:
                fm, _ = read_skill(p)
            except (yaml.YAMLError, UnicodeDecodeError):
                fm = None
            if not isinstance(fm, dict):  # broken or missing frontmatter: validate_skill reports it
                fm = {}
            desc = re.sub(r"\s+", " ", str(fm.get("description", ""))).strip()
            manual = bool(fm.get("disable-model-invocation"))
            out.append({"name": folder, "description": desc, "manual": manual, "path": p})
    return out


def first_sentence(text: str, limit: int = 170) -> str:
    """The first sentence of `text` (up to the first . ! or ? that is followed by a space or the end), cut at a word
    boundary and ended with "…" when it is longer than `limit`. For a plugin README's skill table. readme.py's `_first` (limit
    150, for the main README) differs: it does not end a sentence at "vs.", "e.g." or "i.e.", and this one does, so a description
    with one of those is cut there (today the `ux-settings` and `ux-tooltips` rows in plugins/website-dev-ux-product/README.md)."""
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    s = m.group(1) if m else text
    return s if len(s) <= limit else s[: limit - 1].rsplit(" ", 1)[0] + "…"


def md_escape(text: str) -> str:
    """Escape the | characters that would end a Markdown table cell early."""
    return text.replace("|", "\\|")


def write_text(rel: str, text: str) -> None:
    """Write `text` as UTF-8 to `rel` (a path from the repository root), making the folders it needs."""
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def plugin_meta(p: dict[str, Any], skills: list[Skill]) -> dict[str, str]:
    """plugins/<name>/.claude-plugin/plugin.json, README.md and NOTICE.md, as {path from the repo root: text}."""
    rel = f"plugins/{p['name']}"
    count = len(skills)
    kind = f"{count} skill{'s' if count != 1 else ''}" if count else "MCP connector"
    manifest = {
        "name": p["name"],
        "version": VERSION,
        "description": f"{p['title']}: {kind} by {p['author']} ({p['license'].split(' ')[0]}). {p['best_for']} Packaged by {CFG['packager']} in website-dev-skills.",
        "author": {"name": p["author"]},
        "homepage": REPO_URL,
        "repository": REPO_URL,
        "license": p["license"].split(" ")[0],
        "keywords": ["website", "frontend", "design", "ui", "ux", "animation", p["category"].lower()],
    }

    upstream_links = " + ".join(f"[{u.strip().split(' ')[0]}](https://github.com/{u.strip().split(' ')[0]})" for u in p["upstream"].split("+") if "/" in u.strip().split(" ")[0])
    lines = [
        f"# {p['name']}",
        "",
        f"**{p['title']}** · {kind} · part of [website-dev-skills]({REPO_URL})",
        "",
        f"- **Original author:** {p['author']}",
        f"- **Original source:** {upstream_links or p['upstream']}",
        f"- **License:** {p['license']} (see `LICENSE` in this folder)",
        f"- **Best for:** {p['best_for']}",
        "",
    ]
    lines += [
        "## Install",
        "",
        f"- **claude.ai or desktop app:** download [{p['name']}.plugin]({REPO_URL}/raw/main/dist/{p['name']}.plugin), then go to Customize > Plugins > Add > Upload plugin.",
        f"- **Claude Code (2.1.275 or later):** `/plugin install {p['name']} --marketplace {REPO}`",
        f"- **Claude Code (any version):** `claude plugin marketplace add {REPO}` then `claude plugin install {p['name']}@{MARKET}`",
        "",
    ]
    if p.get("note"):
        lines += [f"> **Before you use it:** {p['note']}", ""]
    lines += ["## Try these prompts", ""] + [f"- {s}" for s in p["samples"]] + [""]
    if skills:
        lines += ["## Skills in this plugin", "", "| Skill | What it does |", "|---|---|"]
        for s in skills:
            tag = " *(run it by name, e.g. `/" + s["name"] + "`)*" if s["manual"] else ""
            lines.append(f"| `{s['name']}` | {md_escape(first_sentence(s['description']))}{tag} |")
        lines.append("")

    notice = [
        f"# NOTICE for {p['name']}",
        "",
        f"The skills in this plugin were written by **{p['author']}** and come from {p['upstream']}.",
        f"They are redistributed under their original license: {p['license']}. The full license text is in `LICENSE` (and any extra `LICENSE-*` file) in this folder.",
        "",
        f"Packaged for Claude by {CFG['packager']} as part of website-dev-skills ({REPO_URL}).",
        "",
        "Changes made while packaging:",
        f"- Plugin renamed to `{p['name']}` and given a new plugin.json.",
        "- Skill descriptions longer than 1024 characters were shortened, and angle brackets were removed, so they pass Claude's plugin validator. Skill instructions are unchanged.",
        "- Repository files that are not part of the skills (git history, CI files, tests) were left out.",
    ]
    if p["name"] == "website-dev-mengto-collection":
        notice.append("- Demo pages, demo videos and preview images not referenced by a skill were removed to keep the download small. They remain in the original repository.")
    if p["name"] == "website-dev-interface-guidelines":
        notice.append("- The original `command.md` was turned into a skill (`web-interface-guidelines`).")
    notice.append("")
    return {
        f"{rel}/.claude-plugin/plugin.json": json.dumps(manifest, indent=2, ensure_ascii=False),
        f"{rel}/README.md": "\n".join(lines),
        f"{rel}/NOTICE.md": "\n".join(notice),
    }


def marketplace_json(total: int) -> str:
    """.claude-plugin/marketplace.json (Claude Code and Customize > Plugins > Add marketplace)."""
    market = {
        "name": MARKET,
        "description": f"website-dev-skills by {CFG['packager']}: {total} open-source skills for building websites with Claude.",
        "owner": {"name": "Rakshith", "url": "https://github.com/aiwithrakshi-dev"},
        "plugins": [
            {"name": p["name"], "source": f"./plugins/{p['name']}", "description": f"{p['title']}: {p['best_for']}", "version": VERSION, "category": p["category"]}
            for p in CFG["plugins"]
        ],
    }
    return json.dumps(market, indent=2, ensure_ascii=False)


def catalog_json(per_plugin: PerPlugin, catalog: list[dict[str, Any]], total: int) -> str:
    """catalog.json: the version, the repository URL, the skill total, one summary per plugin (with its skill count from
    `per_plugin`) and one entry per skill (`catalog`: how to call it and its description)."""
    return json.dumps({"version": VERSION, "repository": REPO_URL, "total_skills": total, "plugins": [
        {"name": p["name"], "title": p["title"], "author": p["author"], "license": p["license"], "upstream": p["upstream"], "skills": len(per_plugin[p["name"]])} for p in CFG["plugins"]
    ], "skills": catalog}, indent=1, ensure_ascii=False)


def skills_doc(per_plugin: PerPlugin, total: int) -> str:
    """docs/SKILLS.md: full catalog with full descriptions."""
    doc = [f"# Full skill catalog ({total} skills)", "", "Every skill in website-dev-skills, grouped by plugin, with its full description.", "Call a skill by name, for example `/website-dev-gsap:gsap-scrolltrigger`, or just describe the task and Claude picks the right one."]
    note = 'A skill marked "(run by name only)" is never started by Claude on its own, so call it by name.'
    if any(not per_plugin[p["name"]] for p in CFG["plugins"]):
        note += " A plugin without skills (a connector) has no section below."
    doc += [note, ""]
    for p in CFG["plugins"]:
        sk = per_plugin[p["name"]]
        if not sk:
            continue
        doc += [f"## {p['name']} ({len(sk)})", "", f"By {p['author']} · {p['license']} · source: {p['upstream']}", ""]
        for s in sk:
            doc.append(f"- **`{s['name']}`**{' (run by name only)' if s['manual'] else ''}: {s['description']}")
        doc.append("")
    return "\n".join(doc)


def generated_files(per_plugin: PerPlugin, catalog: list[dict[str, Any]], total: int) -> dict[str, str]:
    """Every file the build writes from scripts/plugins.json and the skills, except README.md (it needs dist/) and dist/."""
    files = {}
    for p in CFG["plugins"]:
        files.update(plugin_meta(p, per_plugin[p["name"]]))
    files[".claude-plugin/marketplace.json"] = marketplace_json(total)
    files["catalog.json"] = catalog_json(per_plugin, catalog, total)
    files["docs/SKILLS.md"] = skills_doc(per_plugin, total)
    return files


def out_of_date(files: dict[str, str]) -> list[str]:
    """The generated files that differ from what the next build would write, or are missing or not UTF-8 text (for --check;
    it does not fail on them)."""
    stale = []
    for rel, text in files.items():
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                same = f.read() == text
        except (OSError, UnicodeDecodeError):   # a file that is missing or not UTF-8 is not what the build would write
            same = False
        if not same:
            stale.append(rel)
    return stale


# Every key build.py and readme.py read from a plugins.json entry ("note" is optional).
PLUGIN_KEYS = ("name", "title", "author", "license", "upstream", "best_for", "category", "samples")
TABLE_KEYS = ("author", "license", "upstream", "best_for")   # the values readme.py puts into the cells of the plugin and credits tables


def config_errors() -> list[str]:
    """What is wrong with the "plugins" list of plugins.json: a value that is not a list, an entry that is not an object,
    missing keys, a value that is not text (samples must be a list of text) and a plugin listed twice. --check used to
    pass without the keys (the build then stopped with a KeyError), let "samples": "one prompt" through (one README bullet
    per letter), counted a duplicate as another plugin, or blamed it on "skill names repeat across plugins". An entry that
    was a string or null, or a name that was a number, ended in a traceback that did not name plugins.json. A | or a line break in
    author, license, upstream or best_for (TABLE_KEYS) is refused too: it split a row of the README's tables into extra cells.
    A blank text value (`"author": ""`) and a `note` that is not text (a list, a number: the READMEs printed ['a', 'b'] or 5) are
    refused as well; the build wrote an empty "Original author:" and `"author": {"name": ""}` into every file that quotes them.
    A key the build does not read (the typo "notes" for "note") is refused: the build dropped it and --check passed. So is a text
    value with a space or line break at either end: `"license": " MIT"` was written as an empty licence in plugin.json. `"samples": []`
    and a blank prompt in the list are refused too: they left the plugin's "Try these prompts" empty or with an empty bullet.
    A name that is not kebab-case (a space, a capital letter, "_", a doubled or trailing "-") is refused: `claude plugin validate`
    errors on a space and warns that the others break the claude.ai marketplace sync. A best_for that does not end in . ! or ? is
    refused: plugin.json's description puts "Packaged by ..." straight after it."""
    plugins = CFG["plugins"]
    if not isinstance(plugins, list):
        return ["scripts/plugins.json: plugins must be a list of plugin entries"]
    errors = []
    seen = set()
    for i, p in enumerate(plugins, 1):
        if not isinstance(p, dict):
            errors.append(f"scripts/plugins.json: plugin #{i} must be an object with {', '.join(PLUGIN_KEYS)}")
            continue
        name = p.get("name")
        label = name if isinstance(name, str) and name.strip() else f"#{i}"
        missing = [k for k in PLUGIN_KEYS if k not in p]
        if missing:
            errors.append(f"scripts/plugins.json: plugin {label} has no {', '.join(missing)}")
        unknown = [str(k) for k in p if k not in PLUGIN_KEYS and k != "note"]
        if unknown:   # e.g. "notes" for "note": the build would drop it without a word
            errors.append(f"scripts/plugins.json: plugin {label} has {', '.join(unknown)}, which the build does not read "
                          f"(a typo? the keys are {', '.join(PLUGIN_KEYS)} and the optional note)")
        text_keys = [k for k in PLUGIN_KEYS if k != "samples"]
        not_text = [k for k in text_keys + ["note"] if k in p and not isinstance(p[k], str)]
        if not_text:
            errors.append(f"scripts/plugins.json: plugin {label}: {', '.join(not_text)} must be text")
        blank = [k for k in text_keys if isinstance(p.get(k), str) and not p[k].strip()]
        if blank:
            errors.append(f"scripts/plugins.json: plugin {label}: {', '.join(blank)} must not be blank")
        padded = [k for k in text_keys if isinstance(p.get(k), str) and p[k].strip() and p[k] != p[k].strip()]
        if padded:   # license " MIT": split(" ")[0] is "", so plugin.json got an empty licence
            errors.append(f"scripts/plugins.json: plugin {label}: {', '.join(padded)} must not start or end with a space or line break")
        if isinstance(name, str) and name.strip() == name and name and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            # `claude plugin validate` refuses a space in a plugin name and warns that a capital letter, "_" or a doubled or trailing "-" breaks
            # the claude.ai marketplace sync; the install scripts word-split their list, so a space also splits the name in two
            errors.append(f"scripts/plugins.json: plugin {name}: name must be kebab-case (lowercase letters, digits and single hyphens), like website-dev-gsap")
        best = p.get("best_for")
        if isinstance(best, str) and best.strip() == best and best and best[-1] not in ".!?":
            # plugin_meta() writes "<best_for> Packaged by ..." into plugin.json's description: without the stop the two run together
            errors.append(f"scripts/plugins.json: plugin {label}: best_for must end with a full stop (. ! or ?), because plugin.json's description continues with \"Packaged by\" straight after it")
        broken = [k for k in TABLE_KEYS if isinstance(p.get(k), str) and ("|" in p[k] or "\n" in p[k])]
        if broken:
            errors.append(f"scripts/plugins.json: plugin {label}: {', '.join(broken)} must not hold a | or a line break (it goes into a Markdown table row)")
        samples = p.get("samples")
        if "samples" in p and not (isinstance(samples, list) and all(isinstance(x, str) for x in samples)):
            errors.append(f"scripts/plugins.json: plugin {label}: samples must be a list of prompts")
        elif "samples" in p and (not samples or any(not x.strip() for x in samples)):   # [] left "Try these prompts" empty, "" an empty bullet
            errors.append(f"scripts/plugins.json: plugin {label}: samples must hold at least one prompt, and no prompt may be blank")
        if isinstance(name, str) and name:
            if name in seen:
                errors.append(f"scripts/plugins.json: plugin {name} is listed more than once")
            seen.add(name)
    return errors


# The install scripts keep their own list of short plugin names. A plugin added to plugins.json but not to them was
# never installed by "install all", and nothing reported it.
INSTALL_LISTS = {
    "scripts/install-claude-code.sh": r'^ALL="([^"]*)"',
    "scripts/install-claude-code.ps1": r"^\$All = @\(([^)]*)\)",
}


def install_script_errors() -> list[str]:
    """Problems with the plugin lists in the install scripts (INSTALL_LISTS), compared without the website-dev- prefix:
    a script that cannot be read or is not UTF-8 text, a list that cannot be found, a plugin from plugins.json that the script does not
    install, and a name the script lists that plugins.json does not have. A plugin whose name does not start with website-dev- is
    refused too: both scripts put that prefix in front of every name they install, so they would ask for a plugin that does not exist."""
    want = [p["name"].removeprefix("website-dev-") for p in CFG["plugins"]]
    errors = [f"scripts/plugins.json: plugin {p['name']} does not start with website-dev-, which both install scripts put in front of every name"
              for p in CFG["plugins"] if not p["name"].startswith("website-dev-")]
    for rel, pattern in INSTALL_LISTS.items():
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                m = re.search(pattern, f.read(), re.M)
        except OSError as e:
            errors.append(f"{rel}: cannot be read ({e.strerror or e})")
            continue
        except UnicodeDecodeError as e:   # e.g. a .ps1 saved as UTF-16 by a Windows editor
            errors.append(f"{rel}: is not UTF-8 text ({e.reason} at byte {e.start}); save it as UTF-8")
            continue
        if not m:
            errors.append(f"{rel}: its list of plugin names was not found")
            continue
        have = re.findall(r"[a-z0-9-]+", m.group(1))
        missing = [n for n in want if n not in have]
        extra = [n for n in have if n not in want]
        if missing:
            errors.append(f"{rel}: does not install {', '.join(missing)} (listed in scripts/plugins.json)")
        if extra:
            errors.append(f"{rel}: lists {', '.join(extra)}, which scripts/plugins.json does not have")
    return errors


# Files from the repository root that the all-in-one bundle copies into itself.
BUNDLE_ROOT_FILES = ("LICENSE", "THIRD_PARTY_NOTICES.md")


def root_file_errors() -> list[str]:
    """The BUNDLE_ROOT_FILES that are missing. The bundle copies them after the plugin files are written, so a missing file
    used to pass --check and then stop the build with a FileNotFoundError traceback in the middle of it."""
    return [f"{rel}: missing (the all-in-one bundle includes a copy of it)" for rel in BUNDLE_ROOT_FILES
            if not os.path.isfile(os.path.join(ROOT, rel))]


def left_out() -> tuple[list[str], list[str]]:
    """Folders under plugins/ that the build skips without a word: a plugin folder scripts/plugins.json does not list is
    never built, put in the marketplace or installed, and a folder in skills/ without a SKILL.md is not validated, not
    a skill Claude can load, and not copied into the bundle (though it still ships in its plugin's .plugin file)."""
    listed = [p["name"] for p in CFG["plugins"]]
    unlisted = [f"plugins/{d}" for d in sorted(os.listdir(PLUGINS_DIR))
                if os.path.isdir(os.path.join(PLUGINS_DIR, d)) and d not in listed and not d.startswith(".")]
    no_skill = []
    for name in listed:
        sdir = os.path.join(PLUGINS_DIR, name, "skills")
        if os.path.isdir(sdir):
            no_skill += [f"plugins/{name}/skills/{d}" for d in sorted(os.listdir(sdir))
                         if os.path.isdir(os.path.join(sdir, d)) and not d.startswith(".") and not os.path.isfile(os.path.join(sdir, d, "SKILL.md"))]
    return unlisted, no_skill


def fail(errors: list[str]) -> NoReturn:
    """Print every validation error, one per line, and exit with status 1."""
    print("VALIDATION FAILED:")
    for e in errors:
        print("  -", e)
    sys.exit(1)


def zip_dir(src: str, dest: str) -> None:
    """Zip the folder `src` into `dest`, with paths relative to `src`. .git, node_modules, __pycache__ and .DS_Store
    are left out."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for r, ds, fs in os.walk(src):
            ds[:] = [d for d in ds if d not in (".git", "node_modules", "__pycache__")]
            for f in sorted(fs):
                if f == ".DS_Store":
                    continue
                full = os.path.join(r, f)
                z.write(full, os.path.relpath(full, src))


def main() -> None:
    """Validate, then (unless --check) write the plugin files, the bundle, the marketplace, catalog and SKILLS.md files,
    the dist/ archives and README.md, in the order the module docstring lists. With --check it stops after validation and
    the report of out-of-date files, and writes nothing."""
    config = config_errors()  # the loop below reads these keys
    if config:
        fail(config)
    all_errors = install_script_errors() + root_file_errors()
    catalog = []
    per_plugin = {}
    for p in CFG["plugins"]:
        pdir = os.path.join(PLUGINS_DIR, p["name"])
        if not os.path.isdir(pdir):
            all_errors.append(f"missing plugin folder: plugins/{p['name']}")
            continue
        skills = skills_of(pdir)
        for s in skills:
            all_errors += validate_skill(p["name"], s["name"], s["path"])
        if not os.path.isfile(os.path.join(pdir, "LICENSE")) and p["name"] != "website-dev-shadcn-mcp":
            all_errors.append(f"plugins/{p['name']}: LICENSE file is missing")
        per_plugin[p["name"]] = skills
        for s in skills:
            catalog.append({"plugin": p["name"], "skill": s["name"], "invoke": f"/{p['name']}:{s['name']}", "bundle_invoke": f"/{BUNDLE}:{s['name']}", "manual_only": s["manual"], "description": s["description"]})

    names = [c["skill"] for c in catalog]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        all_errors.append("skill names repeat across plugins (the bundle needs unique names): " + ", ".join(dupes))

    if all_errors:
        fail(all_errors)
    total = len(catalog)
    print(f"Validation passed: {len(CFG['plugins'])} plugins, {total} skills.")
    unlisted, no_skill = left_out()
    if unlisted:
        print(f"Not built: {', '.join(unlisted)} (not in scripts/plugins.json, so not in the marketplace or dist/).")
    if no_skill:
        print(f"Not a skill: {', '.join(no_skill)} (no SKILL.md, so it is not validated or bundled and Claude does not load it).")
    files = generated_files(per_plugin, catalog, total)
    if CHECK_ONLY:
        # an edited skill or plugins.json passes --check, but the files built from them still say the old thing
        stale = out_of_date(files)
        if stale:
            shown = ", ".join(stale[:6]) + (f" and {len(stale) - 6} more" if len(stale) > 6 else "")
            print(f"Out of date: the next build rewrites {shown}. Run python3 scripts/build.py (it also rebuilds README.md and dist/).")
        return

    for rel, text in files.items():
        if rel.startswith("plugins/"):
            write_text(rel, text)

    # All-in-one bundle (skills only; the shadcn MCP stays a separate plugin)
    shutil.rmtree(BUILD, ignore_errors=True)
    bdir = os.path.join(BUILD, BUNDLE)
    os.makedirs(os.path.join(bdir, ".claude-plugin"))
    os.makedirs(os.path.join(bdir, "licenses"))
    for p in CFG["plugins"]:
        pdir = os.path.join(PLUGINS_DIR, p["name"])
        for s in per_plugin[p["name"]]:
            shutil.copytree(os.path.dirname(s["path"]), os.path.join(bdir, "skills", s["name"]))
        for f in os.listdir(pdir):
            if f.startswith("LICENSE") and os.path.isfile(os.path.join(pdir, f)):   # a LICENSES/ folder (REUSE layout) is not a licence file
                shutil.copy(os.path.join(pdir, f), os.path.join(bdir, "licenses", f"{p['name']}.{f}"))
        shutil.copy(os.path.join(pdir, "NOTICE.md"), os.path.join(bdir, "licenses", f"{p['name']}.NOTICE.md"))
    for rel in BUNDLE_ROOT_FILES:
        shutil.copy(os.path.join(ROOT, rel), os.path.join(bdir, rel))
    bundle_count = len(os.listdir(os.path.join(bdir, "skills")))
    bundle_manifest = {
        "name": BUNDLE,
        "version": VERSION,
        "description": f"All-in-one website development pack: {bundle_count} skills for design taste, UI polish, UX, animation (GSAP, Framer Motion, Emil Kowalski), 3D/WebGL effects, components (21st.dev) and presentations. Packaged by {CFG['packager']}. Each skill keeps its original author's license (see licenses/).",
        "author": {"name": CFG["packager"]},
        "homepage": REPO_URL,
        "repository": REPO_URL,
        "license": "MIT",
        "keywords": ["website", "frontend", "design", "ui", "ux", "animation", "gsap", "framer-motion", "threejs"],
    }
    with open(os.path.join(bdir, ".claude-plugin", "plugin.json"), "w", encoding="utf-8") as out:
        json.dump(bundle_manifest, out, indent=2, ensure_ascii=False)
    with open(os.path.join(bdir, "README.md"), "w", encoding="utf-8") as out:
        out.write(f"# {BUNDLE}\n\nAll {bundle_count} skills from {REPO_URL} in one plugin. Every skill keeps its original author's license; see `licenses/` and `THIRD_PARTY_NOTICES.md`.\n")

    for rel in (".claude-plugin/marketplace.json", "catalog.json", "docs/SKILLS.md"):
        write_text(rel, files[rel])

    # dist zips
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(DIST)
    for p in CFG["plugins"]:
        zip_dir(os.path.join(PLUGINS_DIR, p["name"]), os.path.join(DIST, f"{p['name']}.plugin"))
    zip_dir(bdir, os.path.join(DIST, f"{BUNDLE}.plugin"))

    from readme import write_readme  # noqa: E402  (scripts/readme.py)
    write_readme(ROOT, CFG, per_plugin, total, bundle_count)
    shutil.rmtree(BUILD, ignore_errors=True)
    print(f"Built {len(CFG['plugins']) + 1} .plugin files in dist/ ({bundle_count} skills in {BUNDLE}.plugin).")


if __name__ == "__main__":
    # Anything other than --check used to fall through to a full rebuild (a mistyped --check, or --help).
    extra = [a for a in sys.argv[1:] if a != "--check"]
    if "-h" in extra or "--help" in extra:
        print(__doc__.strip())
        sys.exit(0)
    if extra:
        sys.exit(f"Unknown argument: {' '.join(extra)}\nUsage: python3 scripts/build.py [--check]   (--check validates only, changes nothing)")
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    main()
