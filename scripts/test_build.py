"""Tests for the pure helpers in scripts/build.py: skill validation, plugins.json checks, the install-script list check
and the text helpers. Run from the repository root:

    python3 -m unittest discover -s scripts -p "test_*.py"

Every test works in a temporary folder or on values it passes in; nothing in the repository is written or rebuilt.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402  (loads scripts/plugins.json, so a broken file stops the tests with its own message)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def skill_md(name="my-skill", description="Does a thing."):
    return f"---\nname: {name}\ndescription: {description}\n---\nBody.\n"


FULL_PLUGIN = {k: "x" for k in build.PLUGIN_KEYS}


class TextHelpers(unittest.TestCase):
    def test_first_sentence_stops_at_the_first_terminator(self):
        self.assertEqual(build.first_sentence("One thing. Another thing."), "One thing.")
        self.assertEqual(build.first_sentence("Really? Yes."), "Really?")

    def test_first_sentence_without_a_terminator_is_the_whole_text(self):
        self.assertEqual(build.first_sentence("no full stop here"), "no full stop here")

    def test_first_sentence_cuts_a_long_sentence_at_a_word(self):
        text = "alpha beta gamma delta epsilon zeta eta theta."
        cut = build.first_sentence(text, limit=20)
        self.assertEqual(cut, "alpha beta gamma…")  # "gamma" is whole: the next word ("delta") would pass the limit
        self.assertLessEqual(len(cut), 20)
        self.assertEqual(build.first_sentence(text, limit=len(text)), text)  # exactly at the limit is kept

    def test_md_escape_protects_table_cells(self):
        self.assertEqual(build.md_escape("a | b"), "a \\| b")
        self.assertEqual(build.md_escape("plain"), "plain")

    def test_write_text_makes_folders_and_writes_utf8(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            build.write_text("a/b/c.txt", "ಕನ್ನಡ …")
            with open(os.path.join(tmp, "a", "b", "c.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "ಕನ್ನಡ …")


class ValidateSkill(unittest.TestCase):
    def problems(self, text, folder="my-skill"):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, folder, "SKILL.md")
            write(path, text)
            return build.validate_skill("plug", folder, path)

    def test_a_good_skill_has_no_problems(self):
        self.assertEqual(self.problems(skill_md()), [])

    def test_name_must_match_its_folder(self):
        errors = self.problems(skill_md(name="other-name"))
        self.assertEqual(len(errors), 1)
        self.assertIn("must match its folder name", errors[0])

    def test_name_format(self):
        errors = self.problems(skill_md(name="My_Skill"), folder="My_Skill")
        self.assertTrue(any("lowercase letters, digits and hyphens" in e for e in errors))

    def test_name_may_not_contain_a_reserved_word(self):
        for name in ("claude-helper", "my-anthropic-skill"):
            errors = self.problems(skill_md(name=name), folder=name)
            self.assertTrue(any("reserved word" in e for e in errors), name)

    def test_name_longer_than_64_is_rejected(self):
        name = "a" * 65
        self.assertTrue(any("max 64" in e for e in self.problems(skill_md(name=name), folder=name)))
        name = "a" * 64
        self.assertEqual(self.problems(skill_md(name=name), folder=name), [])

    def test_description_limits(self):
        self.assertEqual(self.problems(skill_md(description="d" * 1024)), [])
        errors = self.problems(skill_md(description="d" * 1025))
        self.assertEqual(len(errors), 1)
        self.assertIn("1025 characters (max 1024)", errors[0])

    def test_description_may_not_have_angle_brackets(self):
        for d in ("use <b> tags", "a > b", "'a < b'"):
            errors = self.problems(skill_md(description=d))
            self.assertTrue(any("angle brackets" in e for e in errors), d)

    def test_missing_description(self):
        errors = self.problems("---\nname: my-skill\n---\nBody.\n")
        self.assertEqual(errors, ["plug/my-skill: description is missing"])

    def test_no_frontmatter(self):
        self.assertEqual(self.problems("Just text.\n"), ["plug/my-skill: SKILL.md has no valid YAML frontmatter"])

    def test_broken_yaml_names_the_plugin_skill_and_position(self):
        errors = self.problems("---\nname: my-skill\ndescription: [unclosed\n---\nBody.\n")
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^plug/my-skill: SKILL\.md frontmatter is not valid YAML: .*\(line \d+, column \d+\)$")

    def test_the_yaml_error_position_is_a_line_of_the_skill_md_file(self):
        # The frontmatter starts on line 2 of SKILL.md, and the stray tab is the first character of line 3.
        errors = self.problems("---\nname: my-skill\n\tdescription: x\n---\nBody.\n")
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].endswith("(line 3, column 1)"), errors[0])


class SkillsOf(unittest.TestCase):
    def test_lists_skills_in_folder_order_with_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "skills", "b-skill", "SKILL.md"),
                  "---\nname: b-skill\ndescription: |\n  Second\n  line.\ndisable-model-invocation: true\n---\n")
            write(os.path.join(tmp, "skills", "a-skill", "SKILL.md"), skill_md("a-skill", "First."))
            write(os.path.join(tmp, "skills", "no-skill-md", "notes.txt"), "not a skill")
            skills = build.skills_of(tmp)
        self.assertEqual([s["name"] for s in skills], ["a-skill", "b-skill"])
        self.assertEqual([s["manual"] for s in skills], [False, True])
        self.assertEqual(skills[1]["description"], "Second line.")  # whitespace collapsed

    def test_a_plugin_without_a_skills_folder_has_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(build.skills_of(tmp), [])

    def test_broken_frontmatter_gives_an_empty_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "skills", "bad", "SKILL.md"), "---\nname: bad\ndescription: [oops\n---\n")
            write(os.path.join(tmp, "skills", "none", "SKILL.md"), "no frontmatter at all")
            skills = build.skills_of(tmp)
        self.assertEqual([(s["name"], s["description"]) for s in skills], [("bad", ""), ("none", "")])


class ConfigErrors(unittest.TestCase):
    def errors(self, plugins):
        with mock.patch.object(build, "CFG", {"plugins": plugins}):
            return build.config_errors()

    def test_complete_unique_entries_pass(self):
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one"), dict(FULL_PLUGIN, name="two")]), [])

    def test_missing_keys_are_named(self):
        entry = {k: "x" for k in build.PLUGIN_KEYS if k not in ("category", "samples")}
        self.assertEqual(self.errors([entry]), ["scripts/plugins.json: plugin x has no category, samples"])

    def test_an_entry_without_a_name_is_named_by_its_position(self):
        entry = {k: "x" for k in build.PLUGIN_KEYS if k != "name"}
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one"), entry]), ["scripts/plugins.json: plugin #2 has no name"])

    def test_a_plugin_listed_twice_is_reported_once_per_repeat(self):
        errors = self.errors([dict(FULL_PLUGIN, name="one")] * 3)
        self.assertEqual(errors, ["scripts/plugins.json: plugin one is listed more than once"] * 2)

    def test_the_real_plugins_json_is_clean(self):
        self.assertEqual(build.config_errors(), [])


class InstallScriptErrors(unittest.TestCase):
    PLUGINS = [{"name": "website-dev-gsap"}, {"name": "website-dev-21st"}]

    def errors(self, sh_list, ps_list):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), f'#!/bin/bash\nALL="{sh_list}"\n')
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), f"$All = @({ps_list})\n")
            return build.install_script_errors()

    def test_matching_lists_pass(self):
        self.assertEqual(self.errors("gsap 21st", '"gsap","21st"'), [])

    def test_the_order_does_not_matter(self):
        self.assertEqual(self.errors("21st gsap", '"21st","gsap"'), [])

    def test_a_plugin_missing_from_a_script_is_named(self):
        errors = self.errors("gsap", '"gsap","21st"')
        self.assertEqual(errors, ["scripts/install-claude-code.sh: does not install 21st (listed in scripts/plugins.json)"])

    def test_a_name_plugins_json_does_not_have_is_named(self):
        errors = self.errors("gsap 21st", '"gsap","21st","old-one"')
        self.assertEqual(errors, ["scripts/install-claude-code.ps1: lists old-one, which scripts/plugins.json does not have"])

    def test_a_list_that_cannot_be_found_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), "echo no list here\n")
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), '$All = @("gsap","21st")\n')
            self.assertEqual(build.install_script_errors(),
                             ["scripts/install-claude-code.sh: its list of plugin names was not found"])

    def test_an_unreadable_script_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), '$All = @("gsap","21st")\n')
            errors = build.install_script_errors()
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("scripts/install-claude-code.sh: cannot be read ("), errors)

    def test_the_real_install_scripts_match_plugins_json(self):
        self.assertEqual(build.install_script_errors(), [])


class FolderChecks(unittest.TestCase):
    def test_left_out_names_unlisted_plugins_and_folders_without_a_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "PLUGINS_DIR", tmp), \
                mock.patch.object(build, "CFG", {"plugins": [{"name": "listed"}]}):
            write(os.path.join(tmp, "listed", "skills", "ok", "SKILL.md"), skill_md("ok"))
            write(os.path.join(tmp, "listed", "skills", "shared-refs", "notes.md"), "no SKILL.md")
            write(os.path.join(tmp, "listed", "skills", ".hidden", "x.md"), "hidden folders are ignored")
            write(os.path.join(tmp, "newthing", "README.md"), "a plugin folder nobody listed")
            write(os.path.join(tmp, ".claude", "x"), "dot folders are ignored")
            write(os.path.join(tmp, "stray-file.txt"), "files are ignored")
            unlisted, no_skill = build.left_out()
        self.assertEqual(unlisted, ["plugins/newthing"])
        self.assertEqual(no_skill, ["plugins/listed/skills/shared-refs"])

    def test_out_of_date_compares_each_file_with_the_text_the_build_would_write(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            write(os.path.join(tmp, "same.json"), "{}")
            write(os.path.join(tmp, "changed.json"), '{"old": true}')
            stale = build.out_of_date({"same.json": "{}", "changed.json": "{}", "missing.json": "{}"})
        self.assertEqual(stale, ["changed.json", "missing.json"])


if __name__ == "__main__":
    unittest.main()
