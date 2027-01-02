"""Tests for scripts/readme.py: the one-sentence summaries in the skill tables and the README.md that write_readme() writes.

Run from the repository root:

    python3 -m unittest discover -s scripts -p "test_*.py"

Every test except `CopiedSkills` and `RunOnItsOwn` builds a small made-up configuration in a temporary folder (with empty files
standing in for dist/*.plugin). `RunOnItsOwn` runs the real scripts/readme.py and only reads the repository's README.md, to check it is
left byte-identical; `CopiedSkills` reads that README.md and the markdown files under plugins/ (no YAML). Nothing in the repository is
written or rebuilt, and nothing needs PyYAML.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readme import _first, write_readme  # noqa: E402

CFG = {
    "repo": "someone/some-repo", "marketplace": "mk", "bundle": "all-in-one",
    "plugins": [
        {"name": "p-one", "title": "One", "author": "Ann", "best_for": "Pages.", "upstream": "ann/one", "license": "MIT",
         "samples": ["Build a page."]},
        {"name": "p-mcp", "title": "Connector", "author": "Bo", "best_for": "Components.", "upstream": "bo/two + something", "license": "ISC",
         "samples": ["Add a button."], "note": "Needs Node 18."},
    ],
}
PER_PLUGIN = {
    "p-one": [{"name": "alpha", "description": "Does alpha. More detail follows.", "manual": False},
              {"name": "beta", "description": "Pick one | or the other.", "manual": True}],
    "p-mcp": [],
}


class First(unittest.TestCase):
    def test_stops_at_the_first_sentence_end(self) -> None:
        self.assertEqual(_first("Builds pages. Then more."), "Builds pages.")
        self.assertEqual(_first("Is it fast? Yes."), "Is it fast?")
        self.assertEqual(_first("Stop! Go."), "Stop!")

    def test_a_full_stop_inside_a_word_does_not_end_it(self) -> None:
        self.assertEqual(_first("Use v2.5 now. Later."), "Use v2.5 now.")

    def test_an_abbreviation_does_not_end_the_sentence(self) -> None:
        self.assertEqual(_first("Pick autosave vs. explicit Save. Then more."), "Pick autosave vs. explicit Save.")
        self.assertEqual(_first("Use a card, e.g. a pricing card. Then more."), "Use a card, e.g. a pricing card.")
        self.assertEqual(_first("Name it, i.e. the label. Then more."), "Name it, i.e. the label.")
        self.assertEqual(_first("It runs on canvs. Then more."), "It runs on canvs.")   # only a whole "vs" is an abbreviation

    def test_without_a_sentence_end_the_whole_text_is_used(self) -> None:
        self.assertEqual(_first("no terminator here"), "no terminator here")

    def test_a_long_sentence_is_cut_at_a_word_and_ends_with_an_ellipsis(self) -> None:
        out = _first("word " * 60 + "end.", limit=30)
        self.assertEqual(out, "word word word word word…")   # 25 characters: the cut leaves room for the "…" and keeps whole words
        self.assertLessEqual(len(out), 30)

    def test_a_sentence_exactly_at_the_limit_is_kept(self) -> None:
        s = "a" * 29 + "."
        self.assertEqual(_first(s, limit=30), s)


class WriteReadme(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, "dist"))
        for f in ("all-in-one.plugin", "p-one.plugin", "p-mcp.plugin"):
            open(os.path.join(self.root, "dist", f), "wb").close()

    def build(self, cfg: dict[str, Any] = CFG, per_plugin: dict[str, list[dict[str, Any]]] = PER_PLUGIN, total: int = 2, bundle_count: int = 2) -> str:
        write_readme(self.root, cfg, per_plugin, total, bundle_count)
        with open(os.path.join(self.root, "README.md"), encoding="utf-8") as f:
            return f.read()

    def test_it_writes_readme_md_in_the_root_as_utf_8(self) -> None:
        text = self.build()
        self.assertTrue(text.startswith("# website-dev-skills\n"))
        self.assertIn("·", text)   # the page has non-ASCII text, so the bytes below prove the encoding
        with open(os.path.join(self.root, "README.md"), "rb") as f:
            self.assertEqual(f.read(), text.encode("utf-8"))

    def test_the_totals_come_from_the_arguments(self) -> None:
        text = self.build(total=7, bundle_count=6)
        self.assertIn("**7 open-source skills", text)
        self.assertIn("(6 skills in one plugin)", text)
        self.assertIn("All 7 skills, grouped by plugin", text)
        self.assertIn("badge/skills-7-blue", text)
        self.assertIn("**Do 7 skills slow Claude down?**", text)
        self.assertIn("| **all-in-one** (all-in-one) | 6 |", text)   # the bundle row counts bundle_count, not total

    def test_the_download_table_has_the_bundle_row_and_one_row_per_plugin(self) -> None:
        text = self.build()
        self.assertIn("| **all-in-one** (all-in-one) | 2 |", text)
        self.assertIn("| [`p-one`](plugins/p-one) | 2 | Ann | Pages. |", text)
        self.assertIn("raw/main/dist/p-one.plugin", text)

    def test_the_bundle_name_comes_from_the_configuration_in_the_text_and_the_links(self) -> None:
        # the test bundle is called all-in-one, so a name typed into readme.py ("website-dev-skills") cannot pass for the configured one
        text = self.build()
        self.assertIn("You can install everything at once with **`all-in-one`** (2 skills in one plugin)", text)
        self.assertIn("1. Download **[all-in-one.plugin](https://github.com/someone/some-repo/raw/main/dist/all-in-one.plugin)**", text)
        self.assertIn("If you installed the all-in-one bundle, use `/all-in-one:gsap-scrolltrigger`.", text)   # the bundle's own slash command
        self.assertNotIn("/website-dev-skills:", text)

    def test_the_bundle_size_is_in_whole_megabytes(self) -> None:
        with open(os.path.join(self.root, "dist", "all-in-one.plugin"), "r+b") as f:
            f.truncate(3_400_000)   # a sparse file: 3.4 MB
        self.assertIn("all-in-one.plugin) (3 MB) |", self.build())

    def test_each_plugin_gets_a_sample_prompt_heading_with_its_name(self) -> None:
        self.assertIn("\n### One (`p-one`)\n", self.build())

    def test_a_plugin_without_skills_shows_mcp_and_gets_no_skill_table(self) -> None:
        text = self.build()
        self.assertIn("| [`p-mcp`](plugins/p-mcp) | MCP | Bo |", text)
        self.assertIn("<summary><b>p-one</b> · 2 skills · by Ann</summary>", text)
        self.assertNotIn("<b>p-mcp</b>", text)

    def test_a_single_skill_is_not_pluralised(self) -> None:
        per = {"p-one": PER_PLUGIN["p-one"][:1], "p-mcp": []}
        self.assertIn("· 1 skill ·", self.build(per_plugin=per))

    def test_manual_skills_are_tagged_and_pipes_cannot_break_the_table(self) -> None:
        text = self.build()
        self.assertIn("| `alpha` | Does alpha. |", text)
        self.assertIn("| `beta` | Pick one / or the other. *(run by name)* |", text)

    def test_a_plugin_note_is_listed_under_requirements(self) -> None:
        self.assertIn("- **p-mcp:** Needs Node 18.", self.build())

    def test_the_requirements_and_the_layout_point_at_the_plugin_pages_in_docs_plugins(self) -> None:
        # docs/plugins/ is written by hand, so nothing else makes the README link to it.
        text = self.build()
        requirements = text.split("### Requirements", 1)[1].split("\n## ", 1)[0]
        self.assertIn("](docs/plugins/README.md)", requirements)
        self.assertRegex(text, r"(?m)^docs/plugins/ +one page per plugin")

    def test_upstream_names_with_a_slash_become_links_and_others_stay_text(self) -> None:
        text = self.build()
        self.assertIn("[ann/one](https://github.com/ann/one)", text)
        self.assertIn("[bo/two](https://github.com/bo/two)", text)

    def test_every_contents_link_points_at_a_heading_of_the_page(self) -> None:
        text = self.build()
        anchors = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^## (.+)$", text, re.M)}
        links = re.findall(r"^- \[[^\]]+\]\(#([^)]+)\)$", text, re.M)
        self.assertEqual(len(links), 10)
        self.assertEqual([a for a in links if a not in anchors], [])

    def test_every_link_to_a_section_in_the_text_points_at_a_heading_too(self) -> None:
        # The contents list is checked above; the install steps, "How to use", the FAQ and others link to sections as well.
        text = self.build()
        anchors = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^## (.+)$", text, re.M)}
        links = re.findall(r"\]\(#([^)]+)\)", text)
        self.assertGreater(len(links), 10, "expected links in the text besides the 10 in the contents list")
        self.assertEqual(sorted({a for a in links if a not in anchors}), [])

    def test_the_install_commands_use_the_repository_and_marketplace_from_the_config(self) -> None:
        text = self.build()
        for line in ("/plugin install website-dev-gsap --marketplace someone/some-repo",
                     "claude plugin marketplace add someone/some-repo",
                     "claude plugin install website-dev-gsap@mk",
                     "git clone https://github.com/someone/some-repo.git",
                     "cd some-repo",
                     "2. Enter `someone/some-repo` (or `https://github.com/someone/some-repo`)."):
            self.assertIn("\n" + line + "\n", text)
        self.assertIn("with `@mk` at the end, for example `website-dev-gsap@mk`. Run `claude plugin marketplace update mk` first.", text)

    def test_the_number_of_plugins_is_counted_from_the_config(self) -> None:
        text = self.build()
        self.assertIn("3. The 2 plugins now appear in your plugin list.", text)
        self.assertIn("# or install all 2 plugins with the script in this repo", text)
        self.assertIn("plugins-2%20%2B%20all--in--one-purple", text)

    def test_the_faq_commands_use_the_marketplace_name_from_the_config(self) -> None:
        text = self.build()
        for cmd in ("claude plugin marketplace update mk", "claude plugin update website-dev-gsap@mk",
                    "claude plugin disable website-dev-gsap@mk", "claude plugin uninstall website-dev-gsap@mk"):
            self.assertIn("`" + cmd + "`", text)
        self.assertIn("**How do I turn a plugin off or remove it?**", text)
        self.assertEqual(re.findall(r"claude plugin (?:update|disable|uninstall) \S+@(?!mk`)", text), [])

    def test_the_bundle_file_must_exist_because_its_size_is_in_the_download_table(self) -> None:
        os.remove(os.path.join(self.root, "dist", "all-in-one.plugin"))
        with self.assertRaises(FileNotFoundError):
            self.build()

    def test_the_single_plugin_files_are_only_linked_not_read(self) -> None:
        os.remove(os.path.join(self.root, "dist", "p-one.plugin"))
        self.assertIn("raw/main/dist/p-one.plugin", self.build())


def sibling_folders(root: str) -> dict[tuple[str, str], set[str]]:
    """The skill folders that another skill of the same plugin points to with a `../` path, as {(plugin, folder): {skills that point to it}}.

    Every .md file under plugins/<plugin>/skills/<skill>/ is searched for `../name` (a link or a path in backticks), the path is resolved from
    the file's own folder, and it counts only when it lands in another folder of plugins/<plugin>/skills/ that holds a SKILL.md. A `../` that
    stays inside the skill (`../SKILL.md`, `../assets/x.png`) does not count."""
    found: dict[tuple[str, str], set[str]] = {}
    plugins = os.path.join(root, "plugins")
    for plugin in sorted(os.listdir(plugins)):
        skills_dir = os.path.join(plugins, plugin, "skills")
        if not os.path.isdir(skills_dir): continue
        names = {n for n in os.listdir(skills_dir) if os.path.isfile(os.path.join(skills_dir, n, "SKILL.md"))}
        for skill in sorted(names):
            for dirpath, _, filenames in os.walk(os.path.join(skills_dir, skill)):
                for filename in sorted(filenames):
                    if not filename.endswith(".md"): continue
                    with open(os.path.join(dirpath, filename), encoding="utf-8") as f: text = f.read()
                    for m in re.finditer(r"(?:\.\./)+[\w.\-]+", text):
                        first = os.path.relpath(os.path.normpath(os.path.join(dirpath, m.group(0))), skills_dir).split(os.sep)[0]
                        if first in names and first != skill: found.setdefault((plugin, first), set()).add(skill)
    return found


class CopiedSkills(unittest.TestCase):
    """README.md Option 4 tells people to copy single skill folders by hand, and names the folders that a copied skill points to. A skill that
    points to a neighbouring folder (`../choreograph/SKILL.md`) is broken in a lone copy, so each such folder must be named there.
    This reads the repository's own README.md and plugins/ and writes nothing."""

    def tree(self, files: dict[str, str]) -> str:
        """A temporary plugins/ tree holding the given files (relative path -> text); the folder is removed at the end of the test."""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        for rel, text in files.items():
            path = os.path.join(tmp.name, *rel.split("/")); os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f: f.write(text)
        return tmp.name

    def test_a_dot_dot_path_into_another_skill_folder_of_the_plugin_is_found_and_one_inside_the_skill_is_not(self) -> None:
        root = self.tree({
            "plugins/p/skills/a/SKILL.md": "See `../b/SKILL.md`. Back to [top](../SKILL.md) and `../assets/x.png`.",
            "plugins/p/skills/a/references/deep.md": "Read [b](../../b/NOTES.md) and ../../c/SKILL.md and ../../notaskill/x.md.",
            "plugins/p/skills/b/SKILL.md": "Nothing here.",
            "plugins/p/skills/b/NOTES.md": "Not read as a skill, but a folder of b: `../b/SKILL.md` is b itself.",
            "plugins/p/skills/c/SKILL.md": "Also `../a/SKILL.md`.",
            "plugins/q/skills/d/SKILL.md": "`../a/SKILL.md` is another plugin's folder name, and q has no skill a.",
        })
        self.assertEqual(sibling_folders(root), {("p", "b"): {"a"}, ("p", "c"): {"a"}, ("p", "a"): {"c"}})

    def test_option_4_names_every_folder_a_skill_points_to_in_its_own_plugin(self) -> None:
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(root, "README.md"), encoding="utf-8") as f: readme = f.read()
        option_4 = readme.split("### Option 4", 1)[1].split("### Requirements", 1)[0]
        found = sibling_folders(root)
        self.assertTrue(found, "no skill points to a neighbouring folder now, so Option 4's 'a few skills point to a neighbouring skill folder' paragraph is stale")
        for (plugin, folder), users in sorted(found.items()):
            with self.subTest(plugin=plugin, folder=folder):
                self.assertIn(f"`{folder}`", option_4, f"{plugin}: {', '.join(sorted(users))} point to the folder {folder}/, so Option 4 (scripts/readme.py) must say to copy it too")


class RunOnItsOwn(unittest.TestCase):
    """`python3 scripts/readme.py` is not a command: it must say so and leave README.md alone, not exit 0 in silence."""

    def test_it_says_that_build_py_writes_the_readme_and_exits_1_without_touching_it(self) -> None:
        here = os.path.dirname(os.path.abspath(__file__)); readme = os.path.join(here, "..", "README.md")
        with open(readme, "rb") as f: before = f.read()
        r = subprocess.run([sys.executable, os.path.join(here, "readme.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertEqual(r.stdout, "")
        self.assertIn("has no command line", r.stderr); self.assertIn("python3 scripts/build.py", r.stderr); self.assertIn("Nothing was written", r.stderr)
        with open(readme, "rb") as f: self.assertEqual(f.read(), before)

    def test_importing_it_still_prints_and_exits_nothing(self) -> None:
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, %r); import readme; print('ok')" % os.path.dirname(os.path.abspath(__file__))],   # -B: the import would write scripts/__pycache__/readme.*.pyc into the repository
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "ok\n", ""))


if __name__ == "__main__":
    unittest.main()
