"""Tests for the pure helpers in scripts/build.py: skill validation, plugins.json loading and checks, the install-script
list check, the text helpers, the generated plugin files, marketplace and catalog, and zip_dir. Run from the repository root:

    python3 -m unittest discover -s scripts -p "test_*.py"

Most tests work in a temporary folder or on values they pass in. Six classes read the repository itself, to check the
hand-written and generated files against the skills: `ConfigErrors` (THIRD_PARTY_NOTICES.md and the plugin folders),
`SkillNamesTypedIntoTheDocs`, `ReadmeLayoutAndLinks` and `HandWrittenDocs` (README.md, CHANGELOG.md, docs/ and the skills),
and `CommittedGeneratedFilesAreCurrent` and `CommittedReadmeIsCurrent` (which run `--check` on it and write README.md again in
a temporary folder). None of them writes to the repository or rebuilds it.
"""
import datetime
import errno
import fnmatch
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from typing import Any, Callable
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402  (loads scripts/plugins.json, so a broken file stops the tests with its own message)
import yaml  # noqa: E402  (build.py needs it, so it is there once build has loaded)


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def skill_md(name: str = "my-skill", description: str = "Does a thing.") -> str:
    return f"---\nname: {name}\ndescription: {description}\n---\nBody.\n"


FULL_PLUGIN = {**{k: "x" for k in build.PLUGIN_KEYS}, "best_for": "x.", "samples": ["x"]}   # best_for must end with a full stop


class TextHelpers(unittest.TestCase):
    def test_first_sentence_stops_at_the_first_terminator(self) -> None:
        self.assertEqual(build.first_sentence("One thing. Another thing."), "One thing.")
        self.assertEqual(build.first_sentence("Really? Yes."), "Really?")

    def test_first_sentence_without_a_terminator_is_the_whole_text(self) -> None:
        self.assertEqual(build.first_sentence("no full stop here"), "no full stop here")

    def test_first_sentence_cuts_a_long_sentence_at_a_word(self) -> None:
        text = "alpha beta gamma delta epsilon zeta eta theta."
        cut = build.first_sentence(text, limit=20)
        self.assertEqual(cut, "alpha beta gamma…")  # "gamma" is whole: the next word ("delta") would pass the limit
        self.assertLessEqual(len(cut), 20)
        self.assertEqual(build.first_sentence(text, limit=len(text)), text)  # exactly at the limit is kept

    def test_first_sentence_without_a_limit_keeps_170_characters(self) -> None:
        # the plugin README tables call it with no limit; readme.py has its own copy, with 150, for the main README
        fits = "a" * 169 + "."
        self.assertEqual(len(fits), 170)
        self.assertEqual(build.first_sentence(fits), fits)
        too_long = "a" * 170 + "."   # one over: cut, and the "…" counts toward the 170
        self.assertEqual(build.first_sentence(too_long), "a" * 169 + "…")

    def test_md_escape_protects_table_cells(self) -> None:
        self.assertEqual(build.md_escape("a | b"), "a \\| b")
        self.assertEqual(build.md_escape("plain"), "plain")

    def test_write_text_makes_folders_and_writes_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            build.write_text("a/b/c.txt", "ಕನ್ನಡ …")
            with open(os.path.join(tmp, "a", "b", "c.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "ಕನ್ನಡ …")


class ValidateSkill(unittest.TestCase):
    def problems(self, text: str, folder: str = "my-skill") -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, folder, "SKILL.md")
            write(path, text)
            return build.validate_skill("plug", folder, path)

    def test_a_good_skill_has_no_problems(self) -> None:
        self.assertEqual(self.problems(skill_md()), [])

    def test_name_must_match_its_folder(self) -> None:
        errors = self.problems(skill_md(name="other-name"))
        self.assertEqual(len(errors), 1)
        self.assertIn("must match its folder name", errors[0])

    def test_name_format(self) -> None:
        errors = self.problems(skill_md(name="My_Skill"), folder="My_Skill")
        self.assertEqual(errors, ["plug/My_Skill: name 'My_Skill' must be lowercase letters, digits and hyphens (max 64)"])

    def test_name_may_not_contain_a_reserved_word(self) -> None:
        for name in ("claude-helper", "my-anthropic-skill"):
            errors = self.problems(skill_md(name=name), folder=name)
            self.assertEqual(errors, [f"plug/{name}: name may not contain a reserved word"])

    def test_name_longer_than_64_is_rejected(self) -> None:
        name = "a" * 65
        self.assertTrue(any("max 64" in e for e in self.problems(skill_md(name=name), folder=name)))
        name = "a" * 64
        self.assertEqual(self.problems(skill_md(name=name), folder=name), [])

    def test_a_numeric_name_is_read_as_text_not_crashed_on(self) -> None:
        # YAML turns `name: 123` into the integer 123; the checks need text, so validate_skill converts it
        self.assertEqual(self.problems(skill_md(name="123"), folder="123"), [])
        errors = self.problems(skill_md(name="123"), folder="456")
        self.assertEqual(errors, ["plug/456: name '123' must match its folder name"])

    def test_description_limits(self) -> None:
        self.assertEqual(self.problems(skill_md(description="d" * 1024)), [])
        errors = self.problems(skill_md(description="d" * 1025))
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors, ["plug/my-skill: description is 1025 characters (max 1024)"])

    def test_description_may_not_have_angle_brackets(self) -> None:
        for d in ("use <b> tags", "a > b", "'a < b'"):
            errors = self.problems(skill_md(description=d))
            self.assertTrue(any("angle brackets" in e for e in errors), d)

    def test_missing_description(self) -> None:
        errors = self.problems("---\nname: my-skill\n---\nBody.\n")
        self.assertEqual(errors, ["plug/my-skill: description is missing"])

    def test_a_missing_or_empty_name_is_reported_as_missing(self) -> None:
        # a bare `name:` parses to None, which used to be checked as the text "None" and reported twice
        for fm in ("description: Does a thing.", "name:\ndescription: Does a thing.", "name: ''\ndescription: Does a thing.", "name: ' '\ndescription: Does a thing."):
            with self.subTest(frontmatter=fm):
                self.assertEqual(self.problems(f"---\n{fm}\n---\nBody.\n"), ["plug/my-skill: name is missing"])

    def test_a_blank_description_is_missing(self) -> None:
        for value in ("''", "' '", "~", "|\n  "):
            with self.subTest(description=value):
                self.assertEqual(self.problems(f"---\nname: my-skill\ndescription: {value}\n---\nBody.\n"),
                                 ["plug/my-skill: description is missing"])

    def test_a_description_that_is_not_text_is_reported(self) -> None:
        # these used to pass, and the catalog and README then showed str() of the list or number
        for value, kind in (("[a, b]", "list"), ("12", "int"), ("true", "bool")):
            with self.subTest(description=value):
                self.assertEqual(self.problems(f"---\nname: my-skill\ndescription: {value}\n---\nBody.\n"),
                                 [f"plug/my-skill: description must be text, but it parsed as {kind}"])

    def test_no_frontmatter(self) -> None:
        self.assertEqual(self.problems("Just text.\n"), ["plug/my-skill: SKILL.md has no valid YAML frontmatter"])

    def test_broken_yaml_names_the_plugin_skill_and_position(self) -> None:
        errors = self.problems("---\nname: my-skill\ndescription: [unclosed\n---\nBody.\n")
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^plug/my-skill: SKILL\.md frontmatter is not valid YAML: .*\(line \d+, column \d+\)$")

    def test_a_date_that_does_not_exist_is_reported_not_raised(self) -> None:
        # PyYAML reads 2025-02-30 as a date and stops with a plain ValueError, which --check used to show as a traceback
        for value in ("2025-02-30", "2025-13-01", "0000-00-00"):
            with self.subTest(updated=value):
                errors = self.problems(f"---\nname: my-skill\nupdated: {value}\ndescription: Fine.\n---\nBody.\n")
                self.assertEqual(len(errors), 1)
                self.assertRegex(errors[0], r"^plug/my-skill: SKILL\.md frontmatter is not valid YAML: a date that does not exist \(.+\)$")

    def test_a_control_character_is_reported_on_one_line_with_its_line_and_column(self) -> None:
        # PyYAML's ReaderError has no problem_mark, so --check printed its two-line text with a character offset into the frontmatter
        errors = self.problems("---\nname: my-skill\ndescription: bad\x07char\n---\nBody.\n")
        self.assertEqual(errors, ["plug/my-skill: SKILL.md frontmatter is not valid YAML: special characters are not allowed, "
                                  "character #x0007 (line 3, column 17)"])
        # the first frontmatter line is line 2 of the file
        self.assertEqual(self.problems("---\n\x01name: my-skill\n---\nBody.\n"),
                         ["plug/my-skill: SKILL.md frontmatter is not valid YAML: special characters are not allowed, character #x0001 (line 2, column 1)"])

    def test_the_yaml_error_position_is_a_line_of_the_skill_md_file(self) -> None:
        # The frontmatter starts on line 2 of SKILL.md, and the stray tab is the first character of line 3.
        errors = self.problems("---\nname: my-skill\n\tdescription: x\n---\nBody.\n")
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].endswith("(line 3, column 1)"), errors[0])

    def test_a_file_that_is_not_utf_8_is_reported_not_raised(self) -> None:
        # a SKILL.md saved as Windows-1252 ("caf\xe9") used to stop skills_of, and so the whole build and --check, with a UnicodeDecodeError
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "skills", "my-skill", "SKILL.md")
            os.makedirs(os.path.dirname(path))
            with open(path, "wb") as f:
                f.write(b"---\nname: my-skill\ndescription: caf\xe9\n---\n")
            errors = build.validate_skill("plug", "my-skill", path)
            skills = build.skills_of(tmp)
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^plug/my-skill: SKILL\.md is not UTF-8 text \(.+ at byte \d+\); save it as UTF-8$")
        self.assertEqual([(s["name"], s["description"]) for s in skills], [("my-skill", "")])

    def test_a_byte_order_mark_is_named_not_reported_as_missing_frontmatter(self) -> None:
        # the BOM hides the opening "---", so the file used to be reported as having "no valid YAML frontmatter"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "my-skill", "SKILL.md")
            os.makedirs(os.path.dirname(path))
            with open(path, "wb") as f:
                f.write(b"\xef\xbb\xbf" + skill_md().encode("utf-8"))
            errors = build.validate_skill("plug", "my-skill", path)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors, ["plug/my-skill: SKILL.md starts with a byte order mark (BOM), so its frontmatter is not found; "
                                  "save it as UTF-8 without a BOM"])


class ReadSkill(unittest.TestCase):
    def read(self, text: str) -> tuple[Any, str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "SKILL.md")
            with open(path, "w", encoding="utf-8", newline="") as f:  # newline="" keeps \r\n as typed
                f.write(text)
            return build.read_skill(path)

    def test_the_frontmatter_is_the_parsed_block_and_the_body_is_what_follows_it(self) -> None:
        self.assertEqual(self.read("---\nname: a\ndescription: B.\n---\nBody line.\n"),
                         ({"name": "a", "description": "B."}, "Body line.\n"))

    def test_a_file_without_a_block_has_no_frontmatter_and_keeps_all_its_text(self) -> None:
        self.assertEqual(self.read("Just text.\n"), (None, "Just text.\n"))
        self.assertEqual(self.read("Intro\n---\nname: a\n---\nB\n"), (None, "Intro\n---\nname: a\n---\nB\n"))  # must open the file

    def test_a_blank_block_is_an_empty_mapping_not_none(self) -> None:
        self.assertEqual(self.read("---\n\n---\nBody\n"), ({}, "Body\n"))

    def test_dashes_directly_over_dashes_are_not_a_block(self) -> None:
        # FM_RE needs a line between the two `---`, so this file has no frontmatter, unlike the blank block above
        self.assertEqual(self.read("---\n---\nBody\n"), (None, "---\n---\nBody\n"))

    def test_a_block_that_parses_to_nothing_is_an_empty_mapping(self) -> None:
        for block in ("# only a comment", "null", "[]", "0"):
            with self.subTest(block=block):
                self.assertEqual(self.read(f"---\n{block}\n---\nBody\n"), ({}, "Body\n"))

    def test_a_dashed_line_in_the_body_does_not_end_the_block_early(self) -> None:
        fm, body = self.read("---\nname: a\n---\nOne\n---\nTwo\n")
        self.assertEqual((fm, body), ({"name": "a"}, "One\n---\nTwo\n"))

    def test_windows_line_endings_are_accepted(self) -> None:
        self.assertEqual(self.read("---\r\nname: a\r\n---\r\nBody\r\n"), ({"name": "a"}, "Body\n"))

    def test_a_block_that_is_not_a_mapping_is_returned_as_it_parsed(self) -> None:
        # validate_skill is what rejects it, with "no valid YAML frontmatter"
        self.assertEqual(self.read("---\n- a\n- b\n---\nBody\n"), (["a", "b"], "Body\n"))

    def test_broken_yaml_raises_for_the_caller_to_report(self) -> None:
        with self.assertRaises(yaml.YAMLError):
            self.read("---\nname: [oops\n---\n")

    def test_a_date_that_does_not_exist_raises_a_yaml_error_too(self) -> None:
        with self.assertRaises(yaml.YAMLError):
            self.read("---\nupdated: 2025-02-30\n---\n")

    def test_a_control_character_raises_a_yaml_error_naming_its_line_and_column(self) -> None:
        with self.assertRaisesRegex(yaml.YAMLError, r"^special characters are not allowed, character #x0001 \(line 3, column 1\)$"):
            self.read("---\nname: x\n\x01a: b\n---\n")

    def test_a_date_that_exists_is_read_as_a_date(self) -> None:
        self.assertEqual(self.read("---\nupdated: 2025-02-28\n---\n")[0], {"updated": datetime.date(2025, 2, 28)})


class YamlProblem(unittest.TestCase):
    def error(self, text: str) -> yaml.MarkedYAMLError:
        try:
            yaml.safe_load(text)
        except yaml.MarkedYAMLError as err:   # the errors that know their line and column, and carry `.problem`
            return err
        self.fail("the text parsed")

    def test_the_position_is_a_line_and_column_of_the_skill_md_file(self) -> None:
        # the block starts on line 2 of SKILL.md, so line 1 of the YAML is line 2 of the file
        err = self.error("a: [unclosed")
        self.assertEqual(build.yaml_problem(err), f"{err.problem} (line 2, column 13)")   # one line: PyYAML's own text spans three
        self.assertTrue(build.yaml_problem(self.error("a: 1\n\tb: 2")).endswith("(line 3, column 1)"))  # the tab opens YAML line 2

    def test_an_error_without_a_position_is_just_its_text(self) -> None:
        self.assertEqual(build.yaml_problem(ValueError("boom")), "boom")


class Fail(unittest.TestCase):
    def test_it_prints_every_error_under_a_heading_and_exits_with_status_1(self) -> None:
        out = io.StringIO()
        with mock.patch("sys.stdout", out), self.assertRaises(SystemExit) as stop:
            build.fail(["one: wrong", "two: wrong"])
        self.assertEqual(stop.exception.code, 1)
        self.assertEqual(out.getvalue(), "VALIDATION FAILED:\n  - one: wrong\n  - two: wrong\n")


class SkillsOf(unittest.TestCase):
    def test_lists_skills_in_folder_order_with_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "skills", "b-skill", "SKILL.md"),
                  "---\nname: b-skill\ndescription: |\n  Second\n  line.\ndisable-model-invocation: true\n---\n")
            write(os.path.join(tmp, "skills", "a-skill", "SKILL.md"), skill_md("a-skill", "First."))
            write(os.path.join(tmp, "skills", "no-skill-md", "notes.txt"), "not a skill")
            skills = build.skills_of(tmp)
        self.assertEqual([s["name"] for s in skills], ["a-skill", "b-skill"])
        self.assertEqual([s["manual"] for s in skills], [False, True])
        self.assertEqual(skills[1]["description"], "Second line.")  # whitespace collapsed

    def test_a_plugin_without_a_skills_folder_has_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(build.skills_of(tmp), [])

    def test_a_date_that_does_not_exist_gives_an_empty_description_not_a_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "skills", "bad", "SKILL.md"), "---\nname: bad\nupdated: 2025-02-30\ndescription: x\n---\n")
            self.assertEqual([(s["name"], s["description"]) for s in build.skills_of(tmp)], [("bad", "")])

    def test_broken_frontmatter_gives_an_empty_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            write(os.path.join(tmp, "skills", "bad", "SKILL.md"), "---\nname: bad\ndescription: [oops\n---\n")
            write(os.path.join(tmp, "skills", "none", "SKILL.md"), "no frontmatter at all")
            skills = build.skills_of(tmp)
        self.assertEqual([(s["name"], s["description"]) for s in skills], [("bad", ""), ("none", "")])


class ConfigErrors(unittest.TestCase):
    def errors(self, plugins: Any) -> list[str]:   # Any: some tests pass what is not a list on purpose
        with mock.patch.object(build, "CFG", {"plugins": plugins}):
            return build.config_errors()

    def test_complete_unique_entries_pass(self) -> None:
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one"), dict(FULL_PLUGIN, name="two")]), [])

    def test_missing_keys_are_named(self) -> None:
        entry = {k: "x" for k in build.PLUGIN_KEYS if k not in ("category", "samples")}; entry["best_for"] = "x."
        self.assertEqual(self.errors([entry]), ["scripts/plugins.json: plugin x has no category, samples"])

    def test_an_entry_without_a_name_is_named_by_its_position(self) -> None:
        entry = {k: v for k, v in FULL_PLUGIN.items() if k != "name"}
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one"), entry]), ["scripts/plugins.json: plugin #2 has no name"])

    def test_a_plugin_listed_twice_is_reported_once_per_repeat(self) -> None:
        errors = self.errors([dict(FULL_PLUGIN, name="one")] * 3)
        self.assertEqual(errors, ["scripts/plugins.json: plugin one is listed more than once"] * 2)

    def test_samples_that_are_one_string_or_not_text_are_refused(self) -> None:
        for samples in ("Make a hero", [1], None):
            with self.subTest(samples=samples):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", samples=samples)]),
                                 ["scripts/plugins.json: plugin one: samples must be a list of prompts"])

    def test_an_empty_samples_list_or_a_blank_prompt_is_refused(self) -> None:
        # [] left the plugin's "Try these prompts" (and its place in the README's prompt list) with nothing under it, and "" or "  "
        # wrote an empty bullet; --check passed both.
        for samples in ([], [""], ["Make a hero", "  "]):
            with self.subTest(samples=samples):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", samples=samples)]),
                                 ["scripts/plugins.json: plugin one: samples must hold at least one prompt, and no prompt may be blank"])

    def test_a_pipe_or_line_break_in_a_table_cell_is_refused_and_named_per_key(self) -> None:
        for key in build.TABLE_KEYS:
            for bad in ("A | B.", "line one\nline two."):   # the stop keeps best_for's own rule out of the way
                with self.subTest(key=key, value=bad):
                    self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", **{key: bad})]),
                                     [f"scripts/plugins.json: plugin one: {key} must not hold a | or a line break (it goes into a Markdown table row)"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", author="A | B", best_for="x\ny.")]),
                         ["scripts/plugins.json: plugin one: author, best_for must not hold a | or a line break (it goes into a Markdown table row)"])

    def test_the_keys_that_are_not_table_cells_may_hold_a_pipe(self) -> None:
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", title="A | B", samples=["Try a | b."])]), [])

    def test_plugins_that_is_not_a_list_is_refused(self) -> None:
        for plugins in ({}, {"website-dev-gsap": FULL_PLUGIN}, "website-dev-gsap", None):
            with self.subTest(plugins=plugins):
                self.assertEqual(self.errors(plugins), ["scripts/plugins.json: plugins must be a list of plugin entries"])

    def test_an_entry_that_is_not_an_object_is_named_by_its_position(self) -> None:
        keys = ", ".join(build.PLUGIN_KEYS)
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one"), "oops", None, ["name"]]),
                         [f"scripts/plugins.json: plugin #{i} must be an object with {keys}" for i in (2, 3, 4)])

    def test_a_value_that_is_not_text_is_named(self) -> None:
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", title=5, license=None)]),
                         ["scripts/plugins.json: plugin one: title, license must be text"])
        for name in (5, ["one"], None):
            with self.subTest(name=name):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name=name)]), ["scripts/plugins.json: plugin #1: name must be text"])

    def test_a_blank_text_value_is_refused_and_named(self) -> None:
        # "author": "" gave an empty "Original author:" line and "author": {"name": ""} in plugin.json, and passed --check
        for key in (k for k in build.PLUGIN_KEYS if k not in ("name", "samples")):
            for blank in ("", "   "):
                with self.subTest(key=key, value=blank):
                    self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", **{key: blank})]),
                                     [f"scripts/plugins.json: plugin one: {key} must not be blank"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", title="", author=" ")]),
                         ["scripts/plugins.json: plugin one: title, author must not be blank"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="  ")]), ["scripts/plugins.json: plugin #1: name must not be blank"])

    def test_a_note_must_be_text_when_there_is_one_but_may_be_left_out_or_empty(self) -> None:
        # a list or a number passed --check, and the READMEs then showed "['a', 'b']" or "5" as the plugin's note
        note: object
        for note in (["a", "b"], 5, None, {"a": "b"}, True):
            with self.subTest(note=note):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", note=note)]), ["scripts/plugins.json: plugin one: note must be text"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", title=5, note=["a"])]),
                         ["scripts/plugins.json: plugin one: title, note must be text"])
        for note in ("Needs Node.js 18 or newer.", ""):
            with self.subTest(note=note):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", note=note)]), [])

    def test_a_text_value_with_a_space_at_either_end_is_refused_and_named(self) -> None:
        # license " MIT" passed --check and went into plugin.json as "" (the licence is the text before the first space)
        for key in (k for k in build.PLUGIN_KEYS if k not in ("name", "samples")):
            for padded in (" x", "x "):
                with self.subTest(key=key, value=padded):
                    self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", **{key: padded})]),
                                     [f"scripts/plugins.json: plugin one: {key} must not start or end with a space or line break"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", title="x\n", license=" MIT")]),
                         ["scripts/plugins.json: plugin one: title, license must not start or end with a space or line break"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one ")]),
                         ["scripts/plugins.json: plugin one : name must not start or end with a space or line break"])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", license="MIT (see file)")]), [])   # spaces inside are fine

    def test_a_plugin_name_that_is_not_kebab_case_is_refused(self) -> None:
        # `claude plugin validate` refuses "website-dev-foo bar" and warns that a capital letter, "_" or a doubled or trailing "-" breaks the
        # claude.ai marketplace sync; --check passed all of them (only the install-script lists were compared, with a confusing pair of lines)
        for bad in ("Foo", "foo bar", "foo_bar", "foo-", "-foo", "foo--bar", "fóo", "foo.bar"):
            with self.subTest(name=bad):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name=bad)]),
                                 [f"scripts/plugins.json: plugin {bad}: name must be kebab-case (lowercase letters, digits and single hyphens), like website-dev-gsap"])
        for good in ("one", "website-dev-gsap", "a1-b2-c3", "3d"):
            with self.subTest(name=good):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name=good)]), [])

    def test_a_best_for_that_does_not_end_with_a_full_stop_is_refused(self) -> None:
        # plugin_meta() writes f"{best_for} Packaged by ..." into plugin.json, so "Landing pages that do not look templated" ran into it
        for bad in ("Landing pages", "Landing pages,", "Landing pages:", "Landing pages)"):
            with self.subTest(best_for=bad):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", best_for=bad)]),
                                 ["scripts/plugins.json: plugin one: best_for must end with a full stop (. ! or ?), because plugin.json's description "
                                  'continues with "Packaged by" straight after it'])
        for good in ("Landing pages.", "Is it good?", "Ship it!"):
            with self.subTest(best_for=good):
                self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", best_for=good)]), [])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", best_for="")]), ["scripts/plugins.json: plugin one: best_for must not be blank"])   # a blank one is the blank rule's, not this one's

    def test_a_key_the_build_does_not_read_is_refused_and_named(self) -> None:
        # "notes" for "note" passed --check, and the plugin README and the Requirements list lost the warning without a word
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", notes="Needs a key.")]),
                         ["scripts/plugins.json: plugin one has notes, which the build does not read (a typo? the keys are "
                          + ", ".join(build.PLUGIN_KEYS) + " and the optional note)"])
        errors = self.errors([dict(FULL_PLUGIN, name="one", colour="red", Note="x")])
        self.assertEqual(len(errors), 1)
        self.assertIn("plugin one has colour, Note, which", errors[0])
        self.assertEqual(self.errors([dict(FULL_PLUGIN, name="one", note="Needs a key.")]), [])   # "note" is the one optional key

    def test_the_real_plugins_json_is_clean(self) -> None:
        self.assertEqual(build.config_errors(), [])

    def test_a_skill_count_typed_into_a_title_matches_the_plugin_folder(self) -> None:
        # "Meng To Collection (223 skills)" is typed by hand in plugins.json, so it goes stale when a skill is added or removed.
        checked = 0
        for p in build.CFG["plugins"]:
            m = re.search(r"\b(\d+) skills\b", p["title"])
            if m:
                checked += 1
                real = len(build.skills_of(os.path.join(build.ROOT, "plugins", p["name"])))
                self.assertEqual(int(m.group(1)), real, f"{p['name']}: the title says {m.group(1)} skills, the folder has {real}")
        self.assertGreater(checked, 0, "no plugin title quotes a skill count any more: this test can be removed")

    def test_the_third_party_notices_table_lists_every_plugin_with_its_author_and_licence(self) -> None:
        # The table in THIRD_PARTY_NOTICES.md is typed by hand, so a plugin renamed, added or re-credited in plugins.json can leave it behind.
        with open(os.path.join(build.ROOT, "THIRD_PARTY_NOTICES.md"), encoding="utf-8") as f:
            rows = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"^\| (website-dev-[a-z0-9-]+) \| ([^|]+) \| [^|]+ \| ([^|]+) \|$", f.read(), re.M)}
        self.assertEqual(sorted(rows), sorted(p["name"] for p in build.CFG["plugins"]))
        for p in build.CFG["plugins"]:
            author, licence = rows[p["name"]]
            self.assertEqual(author, p["author"], p["name"])
            self.assertEqual(licence.split(" ")[0], p["license"].split(" ")[0], p["name"])

    def test_the_third_party_notices_source_column_links_the_repositories_plugins_json_credits(self) -> None:
        # The Source column is typed by hand too: a repository that moved or was renamed in plugins.json (or a second upstream
        # added with " + ") would leave the notice pointing at the old one. A row that links no GitHub repository, such as the
        # shadcn connector's docs page, is not compared.
        with open(os.path.join(build.ROOT, "THIRD_PARTY_NOTICES.md"), encoding="utf-8") as f:
            rows = {m.group(1): m.group(2) for m in re.finditer(r"^\| (website-dev-[a-z0-9-]+) \| [^|]+ \| ([^|]+) \| [^|]+ \|$", f.read(), re.M)}
        checked = 0
        for p in build.CFG["plugins"]:
            linked = {m.lower() for m in re.findall(r"https://github\.com/([\w.-]+/[\w.-]+)", rows.get(p["name"], ""))}   # a missing row is the sibling test's failure
            if not linked:
                continue
            credited = {piece.strip().split(" ")[0].lower() for piece in p["upstream"].split("+")}
            checked += 1
            self.assertEqual(linked, credited, f"{p['name']}: THIRD_PARTY_NOTICES.md links {sorted(linked)}, plugins.json credits {sorted(credited)}")
        self.assertGreater(checked, 10, "expected most plugins to link a GitHub repository")

    def test_a_skill_named_in_a_sample_prompt_is_a_skill_of_that_plugin(self) -> None:
        # Some sample prompts name a skill by hand: "/review-animations", "(refract-liquid-glass)" or "the design-taste-frontend
        # skill". A skill renamed upstream would leave a prompt in the READMEs that points at nothing. A name in brackets counts
        # only with a hyphen in it, so a one-word remark such as "(fast)" is not mistaken for a skill; "src/components" is not a name either.
        reference = re.compile(r"(?<![\w/])/([a-z0-9]+(?:-[a-z0-9]+)*)|\(([a-z0-9]+(?:-[a-z0-9]+)+)\)|\bthe ([a-z0-9]+(?:-[a-z0-9]+)*) skill")
        checked = 0
        for p in build.CFG["plugins"]:
            skills = {s["name"] for s in build.skills_of(os.path.join(build.ROOT, "plugins", p["name"]))}
            for sample in p["samples"]:
                for m in reference.finditer(sample):
                    checked += 1
                    name = next(g for g in m.groups() if g)
                    self.assertTrue(name in skills, f"{p['name']}: the sample prompt {sample!r} names the skill {name}, which this plugin does not have")
        self.assertGreater(checked, 0, "no sample prompt names a skill any more: this test can be removed")


class SkillNamesTypedIntoTheDocs(unittest.TestCase):
    """readme.py and skills_doc() type a few skill names into their text (the example session, the run-by-name examples, the
    /plugin:skill examples). Unlike the skill tables they are not read from the skills, so an upstream rename or a change to
    disable-model-invocation would leave them wrong. These tests read the committed README.md, docs/SKILLS.md and catalog.json."""

    def setUp(self) -> None:
        def read(rel: str) -> str:
            with open(os.path.join(build.ROOT, *rel.split("/")), encoding="utf-8") as f:
                return f.read()
        self.readme = read("README.md")
        self.docs = {"README.md": self.readme, "docs/SKILLS.md": read("docs/SKILLS.md")}
        self.skills = json.loads(read("catalog.json"))["skills"]

    def test_the_skills_the_example_session_and_tips_name_exist(self) -> None:
        named = [n for m in re.finditer(r"\(loads ([a-z0-9-]+)(?: and ([a-z0-9-]+))?\)", self.readme) for n in m.groups() if n]
        named += re.findall(r"\brun ([a-z0-9-]+) on it", self.readme)
        self.assertGreater(len(named), 0, "the README no longer names skills this way: update this test")
        known = {s["skill"] for s in self.skills}
        self.assertEqual([n for n in named if n not in known], [])

    def test_the_skills_given_as_run_by_name_examples_are_run_by_name_only(self) -> None:
        m = re.search(r"Examples: ([^\n]*)\.\n", self.readme)
        self.assertTrue(m, "the README no longer has an 'Examples:' list of run-by-name skills: update this test")
        assert m
        named = re.findall(r"`/([a-z0-9-]+)`", m.group(1))
        self.assertGreater(len(named), 0)
        manual = {s["skill"] for s in self.skills if s["manual_only"]}
        self.assertEqual([n for n in named if n not in manual], [])

    def test_the_plugin_and_skill_in_each_call_example_exist(self) -> None:
        known = {s["invoke"] for s in self.skills} | {s["bundle_invoke"] for s in self.skills}
        for rel, text in self.docs.items():
            calls = re.findall(r"`(/website-dev-[a-z0-9-]+:[a-z0-9-]+)`", text)
            self.assertGreater(len(calls), 0, rel)
            self.assertEqual([c for c in calls if c not in known], [], rel)


class ReadmeLayoutAndLinks(unittest.TestCase):
    """The "Repository layout" block and the relative links of the committed README.md are typed into readme.py, so they go
    stale when a file is renamed, added or removed (a test file was once left out of the layout). These tests read README.md."""

    def setUp(self) -> None:
        with open(os.path.join(build.ROOT, "README.md"), encoding="utf-8") as f:
            self.readme = f.read()
        block = re.search(r"^Repository layout:\n\n```text\n(.*?)\n```", self.readme, re.M | re.S)
        self.assertTrue(block, "README.md has no 'Repository layout:' block: update this test")
        # the first word of each line is a path; <name> stands for a plugin folder and * for any file name
        assert block
        self.layout = [line.split()[0] for line in block.group(1).splitlines() if line.strip()]

    def test_every_path_in_the_layout_exists(self) -> None:
        self.assertGreater(len(self.layout), 5)
        missing = [path for path in self.layout if not glob.glob(os.path.join(build.ROOT, path.replace("<name>", "*")))]
        self.assertEqual(missing, [])

    def test_every_script_and_docs_page_is_in_the_layout(self) -> None:
        listed = [path.replace("<name>", "*") for path in self.layout]
        found = [f"{folder}/{name}" for folder, suffix in (("scripts", ""), ("docs", ".md")) for name in sorted(os.listdir(os.path.join(build.ROOT, folder)))
                 if os.path.isfile(os.path.join(build.ROOT, folder, name)) and name.endswith(suffix) and not name.startswith(".")]
        self.assertGreater(len(found), 5)
        self.assertEqual([f for f in found if not any(fnmatch.fnmatch(f, pattern) for pattern in listed)], [])

    def test_every_docs_folder_is_in_the_layout(self) -> None:
        folders = [f"docs/{name}/" for name in sorted(os.listdir(os.path.join(build.ROOT, "docs")))
                   if os.path.isdir(os.path.join(build.ROOT, "docs", name))]
        self.assertGreater(len(folders), 1)
        self.assertEqual([folder for folder in folders if folder not in self.layout], [])

    def test_the_changelog_is_in_the_layout(self) -> None:
        self.assertTrue(os.path.isfile(os.path.join(build.ROOT, "CHANGELOG.md")))
        self.assertIn("CHANGELOG.md", self.layout)

    def test_option_4_names_every_skill_folder_that_another_skill_points_to(self) -> None:
        # copying one skill folder by hand loses the folders it links to with ../, so the README names them (found by reading every .md under skills/)
        pointed_at = set()
        for md in glob.glob(os.path.join(build.ROOT, "plugins", "*", "skills", "*", "**", "*.md"), recursive=True):
            skill_dir = os.path.join(*os.path.relpath(md, build.ROOT).split(os.sep)[:4])
            with open(md, encoding="utf-8", errors="replace") as f:
                text = f.read()
            for ref in re.findall(r"(?:\]\(|`)((?:\.\./)+[A-Za-z0-9_][A-Za-z0-9_./-]*)", text):
                target = os.path.normpath(os.path.join(os.path.dirname(os.path.relpath(md, build.ROOT)), ref.rstrip(".,;:")))
                parts = target.split(os.sep)
                if len(parts) > 4 and parts[:2] == skill_dir.split(os.sep)[:2] and parts[:4] != skill_dir.split(os.sep):
                    pointed_at.add(parts[3])
        self.assertGreater(len(pointed_at), 3)
        section = re.search(r"^### Option 4.*?^### ", self.readme, re.M | re.S)
        self.assertTrue(section, "README.md has no '### Option 4' section followed by another '### ' heading: update this test")
        assert section
        option_4 = section.group(0)
        self.assertEqual([name for name in sorted(pointed_at) if f"`{name}`" not in option_4], [])

    def test_option_4_names_the_sibling_skills_whose_scripts_making_of_film_and_room_short_run(self) -> None:
        # these two say "html-explainer-video/scripts/words.py" and "builds on long-video-to-short (build_voice.py, export.py, ...)" in plain
        # words, not with ../ links, so the test above cannot see them; a hand-copied folder without the sibling cannot run those scripts
        skills = os.path.join(build.ROOT, "plugins", "website-dev-mengto-collection", "skills")

        def read(*parts: str) -> str:
            with open(os.path.join(skills, *parts), encoding="utf-8") as f:
                return f.read()

        self.assertIn("html-explainer-video/scripts/words.py", read("making-of-film", "SKILL.md"))
        self.assertTrue(os.path.isfile(os.path.join(skills, "html-explainer-video", "scripts", "words.py")))
        self.assertFalse(os.path.exists(os.path.join(skills, "making-of-film", "scripts", "words.py")))
        room_short = read("room-short-9x16", "SKILL.md")
        for script in ("build_voice.py", "export.py", "sync_check.py"):
            self.assertIn(script, room_short)
            self.assertTrue(os.path.isfile(os.path.join(skills, "long-video-to-short", "scripts", script)), script)
            self.assertFalse(os.path.exists(os.path.join(skills, "room-short-9x16", "scripts", script)), script)
        section = re.search(r"^### Option 4.*?^### ", self.readme, re.M | re.S)
        assert section
        self.assertIn("`html-explainer-video` (for `making-of-film`)", section.group(0))
        self.assertIn("`long-video-to-short` (for `room-short-9x16`)", section.group(0))

    def test_every_relative_link_points_at_a_file_or_folder(self) -> None:
        links = [link.split("#")[0] for link in re.findall(r"\]\(([^)\s]+)\)", self.readme) if not link.startswith(("http", "#"))]
        self.assertGreater(len(links), 5)
        self.assertEqual([link for link in links if not os.path.exists(os.path.join(build.ROOT, link))], [])


class HandWrittenDocs(unittest.TestCase):
    """CHANGELOG.md, docs/ADDING_A_PLUGIN.md and the pages in docs/plugins/ are written by hand, so nothing generated keeps them
    in step: a page that was renamed, a plugin that has none, or a link that points at a heading that is gone. ADDING_A_PLUGIN.md
    step 6 asks a person to add the page and its index row. These tests read the committed files."""

    DOCS = ("CHANGELOG.md", "docs/ADDING_A_PLUGIN.md")

    def read(self, rel: str) -> str:
        with open(os.path.join(build.ROOT, *rel.split("/")), encoding="utf-8") as f:
            return f.read()

    def pages(self) -> list[str]:
        folder = os.path.join(build.ROOT, "docs", "plugins")
        return sorted(n for n in os.listdir(folder) if n.startswith("website-dev-") and n.endswith(".md"))

    def test_every_plugin_page_belongs_to_a_plugin_of_plugins_json(self) -> None:
        names = {p["name"] for p in build.CFG["plugins"]}
        self.assertGreater(len(self.pages()), 3)
        self.assertEqual([n for n in self.pages() if n[:-3] not in names], [])

    def test_the_index_links_every_page_and_names_every_plugin(self) -> None:
        index = self.read("docs/plugins/README.md")
        table = re.findall(r"^\| \[`(website-dev-[a-z0-9-]+)`\]\(([^)]+)\) \|", index, re.M)
        without_page = index.split("## Plugins without a page", 1)[1]
        self.assertGreater(len(table), 3)
        self.assertEqual([(n, link) for n, link in table if link != f"{n}.md"], [])     # each row links its own page
        self.assertEqual(sorted(n + ".md" for n, _ in table), self.pages())            # every page is in the table, and no row lacks one
        for p in build.CFG["plugins"]:
            in_table = any(n == p["name"] for n, _ in table)
            self.assertTrue(in_table or f"`{p['name']}`" in without_page, f"{p['name']} is in neither the table nor 'Plugins without a page'")
            self.assertFalse(in_table and f"`{p['name']}`" in without_page, f"{p['name']} is listed as having a page and as having none")

    def test_a_skill_count_that_opens_a_plugin_page_matches_the_plugin_folder(self) -> None:
        # "8 skills from 21st.dev ..." is typed by hand at the start of a page, so it goes stale when a skill is added or removed.
        # (A page for a one-skill plugin opens with the skill's name instead, and has no count to check.)
        checked = 0
        for name in self.pages():
            m = re.search(r"^(\d+) skills\b", self.read(f"docs/plugins/{name}"), re.M)
            if m:
                checked += 1
                real = len(build.skills_of(os.path.join(build.ROOT, "plugins", name[:-3])))
                self.assertEqual(int(m.group(1)), real, f"docs/plugins/{name} says {m.group(1)} skills, the plugin folder has {real}")
        self.assertGreater(checked, 2, "these pages no longer open with a skill count this test can read: update it")

    def test_every_relative_link_and_anchor_in_the_hand_written_docs_resolves(self) -> None:
        def anchors(rel: str) -> set[str]:
            text = re.sub(r"^```.*?^```", "", self.read(rel), flags=re.M | re.S)
            return {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#{1,6} +(.+?) *#*$", text, re.M)}
        pages = [f"docs/plugins/{n}" for n in self.pages()]
        checked = 0
        for rel in (*self.DOCS, "docs/plugins/README.md", *pages):
            text = re.sub(r"`[^`\n]*`", "", re.sub(r"^```.*?^```", "", self.read(rel), flags=re.M | re.S))   # a link shown as code is not a link
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if re.match(r"[a-z][a-z0-9+.-]*:", target):
                    continue                                                           # https://, mailto:
                path, _, fragment = target.partition("#")
                dest = os.path.normpath(os.path.join(os.path.dirname(rel), path)) if path else rel
                checked += 1
                self.assertTrue(os.path.exists(os.path.join(build.ROOT, dest)), f"{rel}: {target} points at nothing")
                if fragment and dest.endswith(".md"):
                    self.assertIn(fragment, anchors(dest), f"{rel}: {target} points at a heading that is not in {dest}")
        self.assertGreater(checked, 10, "these docs no longer have relative links this test can read: update it")


class CommittedGeneratedFilesAreCurrent(unittest.TestCase):
    """The unit tests above build in temporary folders, so an edit to scripts/plugins.json, to a skill's description or to
    build.py's output format passed all of them while each plugin's plugin.json, README.md and NOTICE.md, marketplace.json,
    catalog.json and docs/SKILLS.md still said the old thing. `build.py --check` compares them with what the next build would
    write and writes nothing; this runs it on the repository itself. (README.md has its own test below, since --check
    leaves it out.)"""

    def test_build_check_finds_every_generated_file_up_to_date(self) -> None:
        result = subprocess.run([sys.executable, "-B", os.path.join(build.ROOT, "scripts", "build.py"), "--check"],
                                cwd=build.ROOT, capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        out_of_date = [line for line in result.stdout.splitlines() if line.startswith("Out of date")]
        self.assertEqual(out_of_date, [], "run python3 scripts/build.py to rewrite them")


class CommittedReadmeIsCurrent(unittest.TestCase):
    """`build.py --check` leaves README.md out of its out-of-date list (the README needs dist/ for the size of the bundle), so
    an edit to scripts/readme.py, to plugins.json or to a skill's description passed both --check and every other test while
    README.md still said the old thing. This writes the README again in a temporary folder and compares it with the
    committed one. Nothing in the repository is written."""

    def test_readme_md_is_what_readme_py_writes_now(self) -> None:
        from readme import write_readme
        per_plugin = {p["name"]: build.skills_of(os.path.join(build.ROOT, "plugins", p["name"])) for p in build.CFG["plugins"]}
        total = sum(len(skills) for skills in per_plugin.values())
        bundle = f"{build.BUNDLE}.plugin"
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "dist"))
            with open(os.path.join(tmp, "dist", bundle), "wb") as f:
                f.truncate(os.path.getsize(os.path.join(build.ROOT, "dist", bundle)))   # only its size goes into the README
            write_readme(tmp, build.CFG, per_plugin, total, total)
            with open(os.path.join(tmp, "README.md"), encoding="utf-8") as f:
                fresh = f.read().splitlines()
        with open(os.path.join(build.ROOT, "README.md"), encoding="utf-8") as f:
            committed = f.read().splitlines()
        first = next((i for i, (a, b) in enumerate(zip(committed, fresh)) if a != b), min(len(committed), len(fresh)))
        self.assertTrue(committed == fresh,
                        f"README.md is out of date from line {first + 1}: run python3 scripts/build.py\n"
                        f"  committed: {committed[first][:150] if first < len(committed) else '(ends)'}\n"
                        f"  now:       {fresh[first][:150] if first < len(fresh) else '(ends)'}")


class InstallScriptErrors(unittest.TestCase):
    PLUGINS = [{"name": "website-dev-gsap"}, {"name": "website-dev-21st"}]

    def errors(self, sh_list: str, ps_list: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), f'#!/bin/bash\nALL="{sh_list}"\n')
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), f"$All = @({ps_list})\n")
            return build.install_script_errors()

    def test_matching_lists_pass(self) -> None:
        self.assertEqual(self.errors("gsap 21st", '"gsap","21st"'), [])

    def test_a_plugin_without_the_website_dev_prefix_is_refused(self) -> None:
        # both install scripts run `claude plugin install website-dev-<name>`: a plugin called "gsap" would be asked for as
        # "website-dev-gsap", which does not exist, while the two lists still agree with plugins.json
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": [{"name": "website-dev-gsap"}, {"name": "gsap2"}]}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), '#!/bin/bash\nALL="gsap gsap2"\n')
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), '$All = @("gsap","gsap2")\n')
            errors = build.install_script_errors()
        self.assertEqual(errors, ["scripts/plugins.json: plugin gsap2 does not start with website-dev-, which both install scripts put in front of every name"])

    def test_the_order_does_not_matter(self) -> None:
        self.assertEqual(self.errors("21st gsap", '"21st","gsap"'), [])

    def test_a_plugin_missing_from_a_script_is_named(self) -> None:
        errors = self.errors("gsap", '"gsap","21st"')
        self.assertEqual(errors, ["scripts/install-claude-code.sh: does not install 21st (listed in scripts/plugins.json)"])

    def test_a_name_plugins_json_does_not_have_is_named(self) -> None:
        errors = self.errors("gsap 21st", '"gsap","21st","old-one"')
        self.assertEqual(errors, ["scripts/install-claude-code.ps1: lists old-one, which scripts/plugins.json does not have"])

    def test_a_list_that_cannot_be_found_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), "echo no list here\n")
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), '$All = @("gsap","21st")\n')
            self.assertEqual(build.install_script_errors(),
                             ["scripts/install-claude-code.sh: its list of plugin names was not found"])

    def test_an_unreadable_script_is_reported_not_raised(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.ps1"), '$All = @("gsap","21st")\n')
            errors = build.install_script_errors()
        # the reason is the operating system's wording alone, with no "[Errno 2]" and no path (CHANGELOG.md quotes this text)
        self.assertEqual(errors, [f"scripts/install-claude-code.sh: cannot be read ({os.strerror(errno.ENOENT)})"])

    def test_a_script_that_is_not_utf_8_is_reported_not_raised(self) -> None:
        # a .ps1 saved as UTF-16 (its BOM is 0xFF 0xFE) used to stop the whole --check with a UnicodeDecodeError
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            write(os.path.join(tmp, "scripts", "install-claude-code.sh"), '#!/bin/bash\nALL="gsap 21st"\n')
            with open(os.path.join(tmp, "scripts", "install-claude-code.ps1"), "wb") as f:
                f.write('$All = @("gsap","21st")\n'.encode("utf-16"))
            errors = build.install_script_errors()
        self.assertEqual(len(errors), 1)
        self.assertRegex(errors[0], r"^scripts/install-claude-code\.ps1: is not UTF-8 text \(.+ at byte \d+\); save it as UTF-8$")

    def test_a_non_utf_8_script_is_reported_whichever_script_it_is(self) -> None:
        # The .sh is read first: when it was the unreadable one nothing had been matched yet, so skipping its list
        # failed with UnboundLocalError. When the .ps1 is the unreadable one, the .sh's match is still in hand, so
        # that case alone cannot tell whether the .ps1's list was skipped or the old match was reused.
        bad = b'#!/bin/bash\n\xff\xfe\n'
        good_ps1 = '$All = @("gsap","21st")\n'
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp), \
                mock.patch.object(build, "CFG", {"plugins": self.PLUGINS}):
            sh = os.path.join(tmp, "scripts", "install-claude-code.sh")
            ps1 = os.path.join(tmp, "scripts", "install-claude-code.ps1")
            write(ps1, good_ps1)
            with open(sh, "wb") as f:
                f.write(bad)
            only_sh = build.install_script_errors()
            with open(ps1, "wb") as f:
                f.write(bad)
            both = build.install_script_errors()
        self.assertEqual(len(only_sh), 1)
        self.assertRegex(only_sh[0], r"^scripts/install-claude-code\.sh: is not UTF-8 text \(.+ at byte \d+\); save it as UTF-8$")
        self.assertEqual([e.split(":")[0] for e in both], ["scripts/install-claude-code.sh", "scripts/install-claude-code.ps1"])
        self.assertTrue(all("is not UTF-8 text" in e for e in both))

    def test_the_real_install_scripts_match_plugins_json(self) -> None:
        self.assertEqual(build.install_script_errors(), [])


class FolderChecks(unittest.TestCase):
    def test_left_out_names_unlisted_plugins_and_folders_without_a_skill_md(self) -> None:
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

    def test_out_of_date_compares_each_file_with_the_text_the_build_would_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            write(os.path.join(tmp, "same.json"), "{}")
            write(os.path.join(tmp, "changed.json"), '{"old": true}')
            stale = build.out_of_date({"same.json": "{}", "changed.json": "{}", "missing.json": "{}"})
        self.assertEqual(stale, ["changed.json", "missing.json"])

    def test_a_generated_file_that_is_not_utf_8_is_out_of_date_not_a_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            with open(os.path.join(tmp, "latin1.md"), "wb") as f:
                f.write(b"caf\xe9\n")
            self.assertEqual(build.out_of_date({"latin1.md": "caf\u00e9\n"}), ["latin1.md"])


class RootFileErrors(unittest.TestCase):
    def test_a_missing_file_is_named_and_present_files_are_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(build, "ROOT", tmp):
            write(os.path.join(tmp, "LICENSE"), "MIT")
            self.assertEqual(build.root_file_errors(), ["THIRD_PARTY_NOTICES.md: missing (the all-in-one bundle includes a copy of it)"])
            write(os.path.join(tmp, "THIRD_PARTY_NOTICES.md"), "Notices.")
            self.assertEqual(build.root_file_errors(), [])

    def test_the_real_repository_has_the_files_the_bundle_copies(self) -> None:
        self.assertEqual(build.root_file_errors(), [])


class LoadConfig(unittest.TestCase):
    def load(self, text: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "plugins.json")
            write(path, text)
            return build.load_config(path)

    def test_a_complete_file_is_returned_as_it_is(self) -> None:
        text = '{"repo": "o/r", "marketplace": "m", "bundle": "b", "version": "1.0.0", "packager": "p", "plugins": []}'
        self.assertEqual(self.load(text)["repo"], "o/r")

    def test_invalid_json_stops_with_a_message_that_names_the_file(self) -> None:
        with self.assertRaises(SystemExit) as stop:
            self.load('{"repo": ')
        self.assertTrue(str(stop.exception).startswith("scripts/plugins.json is not valid JSON: "))

    def test_missing_keys_are_all_named_in_one_message(self) -> None:
        with self.assertRaises(SystemExit) as stop:
            self.load('{"repo": "o/r", "marketplace": "m", "bundle": "b", "plugins": []}')
        self.assertEqual(str(stop.exception), "scripts/plugins.json has no version, packager")

    GOOD = {"repo": "o/r", "marketplace": "m", "bundle": "b", "version": "1.0.0", "packager": "p", "plugins": []}

    def refused(self, **change: Any) -> str:
        with self.assertRaises(SystemExit) as stop:
            self.load(json.dumps({**self.GOOD, **change}))
        return str(stop.exception)

    def test_a_file_that_is_not_one_json_object_is_refused_in_one_line(self) -> None:
        for text in ("null", "5", '"text"', "[]", '[{"repo": "o/r"}]'):
            with self.subTest(text=text), self.assertRaises(SystemExit) as stop:
                self.load(text)
            self.assertEqual(str(stop.exception), "scripts/plugins.json must hold one JSON object with repo, marketplace, bundle, version, packager and plugins")

    def test_the_five_text_keys_must_be_text_that_is_not_empty(self) -> None:
        for key in ("repo", "marketplace", "bundle", "version", "packager"):
            for bad in (5, None, ["x"], "", "   "):
                with self.subTest(key=key, value=bad):
                    self.assertEqual(self.refused(**{key: bad}), f"scripts/plugins.json: {key} must be text that is not empty")
        self.assertEqual(self.refused(repo=5, version=None), "scripts/plugins.json: repo, version must be text that is not empty")

    def test_repo_must_be_owner_slash_name(self) -> None:
        for bad in ("no-slash", "a/b/c", "/name", "owner/", "own er/name"):
            with self.subTest(repo=bad):
                self.assertEqual(self.refused(repo=bad), f'scripts/plugins.json: repo must be "owner/name" as on github.com, not {bad!r}')

    def test_a_file_that_is_not_utf_8_is_named_like_a_json_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "plugins.json")
            with open(path, "wb") as f:
                f.write(b'{"repo": "\xff\xfe"}')
            with self.assertRaises(SystemExit) as stop:
                build.load_config(path)
        self.assertTrue(str(stop.exception).startswith("scripts/plugins.json is not valid JSON: "))


FAKE_PLUGINS = [
    dict(FULL_PLUGIN, name="website-dev-one", title="One", author="Ann", license="MIT (see file)", upstream="ann/one + bob/two",
         best_for="Pages.", category="Motion", samples=["Try A.", "Try B."]),
    dict(FULL_PLUGIN, name="website-dev-two", title="Two", author="Bob", license="ISC", upstream="no slash here",
         best_for="Tools.", category="MCP", samples=["Try C."]),
]
FAKE_SKILLS = [
    {"name": "alpha", "description": "Does a | b. More text.", "manual": False, "path": "unused"},
    {"name": "beta", "description": "Only by name.", "manual": True, "path": "unused"},
]


def with_fake_config(test: Callable[[Any], None]) -> Callable[[Any], None]:
    """Run `test` against a two-plugin plugins.json with a made-up repository, so no expected text depends on the real file."""
    patch = mock.patch.multiple(
        build, CFG={"packager": "Pack Er", "plugins": FAKE_PLUGINS}, REPO="o/r", REPO_URL="https://github.com/o/r",
        MARKET="mk", BUNDLE="bundle-x", VERSION="9.9.9")

    def wrapper(self: Any) -> None:
        with patch:
            test(self)
    return wrapper


class PluginMeta(unittest.TestCase):
    @with_fake_config
    def test_writes_the_manifest_readme_and_notice_under_the_plugin_folder(self) -> None:
        files = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)
        self.assertEqual(sorted(files), ["plugins/website-dev-one/.claude-plugin/plugin.json",
                                         "plugins/website-dev-one/NOTICE.md", "plugins/website-dev-one/README.md"])

    @with_fake_config
    def test_the_manifest_takes_the_licence_name_before_the_first_space(self) -> None:
        manifest = json.loads(build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)["plugins/website-dev-one/.claude-plugin/plugin.json"])
        self.assertEqual(manifest["license"], "MIT")
        self.assertEqual(manifest["version"], "9.9.9")
        self.assertEqual(manifest["keywords"][-1], "motion")
        self.assertEqual(manifest["description"],
                         "One: 2 skills by Ann (MIT). Pages. Packaged by Pack Er in website-dev-skills.")

    @with_fake_config
    def test_the_skill_count_is_singular_for_one_and_a_connector_for_none(self) -> None:
        def readme_line(skills: list[Any]) -> str:
            return build.plugin_meta(FAKE_PLUGINS[0], skills)["plugins/website-dev-one/README.md"].splitlines()[2]
        self.assertIn(" · 1 skill · ", readme_line(FAKE_SKILLS[:1]))
        self.assertIn(" · 2 skills · ", readme_line(FAKE_SKILLS))
        self.assertIn(" · MCP connector · ", readme_line([]))

    @with_fake_config
    def test_the_readme_lists_each_skill_with_an_escaped_first_sentence_and_marks_manual_ones(self) -> None:
        readme = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        self.assertIn("| `alpha` | Does a \\| b. |", readme)
        self.assertIn("| `beta` | Only by name. *(run it by name, e.g. `/beta`)* |", readme)

    @with_fake_config
    def test_the_readme_install_lines_use_the_repository_marketplace_and_plugin_name(self) -> None:
        readme = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        for line in ("- **claude.ai or desktop app:** download [website-dev-one.plugin](https://github.com/o/r/raw/main/dist/website-dev-one.plugin), then go to Customize > Plugins > Add > Upload plugin.",
                     "- **Claude Code (2.1.275 or later):** `/plugin install website-dev-one --marketplace o/r`",
                     "- **Claude Code (any version):** `claude plugin marketplace add o/r` then `claude plugin install website-dev-one@mk`"):
            self.assertIn("\n" + line + "\n", readme)

    @with_fake_config
    def test_the_manifest_and_notice_name_the_author_the_source_and_the_repository(self) -> None:
        files = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)
        manifest = json.loads(files["plugins/website-dev-one/.claude-plugin/plugin.json"])
        self.assertEqual((manifest["name"], manifest["author"], manifest["homepage"], manifest["repository"]),
                         ("website-dev-one", {"name": "Ann"}, "https://github.com/o/r", "https://github.com/o/r"))
        self.assertIn("written by **Ann** and come from ann/one + bob/two.", files["plugins/website-dev-one/NOTICE.md"])

    @with_fake_config
    def test_a_plugin_without_skills_has_no_skill_table(self) -> None:
        readme = build.plugin_meta(FAKE_PLUGINS[1], [])["plugins/website-dev-two/README.md"]
        self.assertNotIn("## Skills in this plugin", readme)
        self.assertIn("## Try these prompts", readme)

    @with_fake_config
    def test_upstream_repositories_become_links_and_other_text_is_kept(self) -> None:
        one = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        self.assertIn("[ann/one](https://github.com/ann/one) + [bob/two](https://github.com/bob/two)", one)
        two = build.plugin_meta(FAKE_PLUGINS[1], [])["plugins/website-dev-two/README.md"]
        self.assertIn("- **Original source:** no slash here", two)

    @with_fake_config
    def test_a_slash_after_the_first_word_is_not_taken_for_a_repository(self) -> None:
        # readme.py's credits table links a piece only when its FIRST word is owner/name; the plugin README must agree, or it
        # shows a link to github.com/Some for "Some Org (see a/b)" where the main README shows the text
        plugin = dict(FAKE_PLUGINS[0], upstream="Some Org (see a/b)")
        text = build.plugin_meta(plugin, FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        self.assertIn("- **Original source:** Some Org (see a/b)\n", text)
        self.assertNotIn("github.com/Some", text)
        mixed = dict(FAKE_PLUGINS[0], upstream="ann/one (fork) + Some Org (see a/b)")
        self.assertIn("- **Original source:** [ann/one](https://github.com/ann/one)\n", build.plugin_meta(mixed, FAKE_SKILLS)["plugins/website-dev-one/README.md"])

    @with_fake_config
    def test_an_optional_note_is_shown_before_the_prompts(self) -> None:
        plain = build.plugin_meta(FAKE_PLUGINS[0], FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        self.assertNotIn("Before you use it", plain)
        noted = build.plugin_meta(dict(FAKE_PLUGINS[0], note="Needs a key."), FAKE_SKILLS)["plugins/website-dev-one/README.md"]
        self.assertLess(noted.index("> **Before you use it:** Needs a key."), noted.index("## Try these prompts"))

    @with_fake_config
    def test_two_plugins_get_an_extra_line_in_their_notice(self) -> None:
        def notice(name: str) -> str:
            return build.plugin_meta(dict(FAKE_PLUGINS[0], name=name), [])[f"plugins/{name}/NOTICE.md"]
        self.assertIn("Demo pages, demo videos", notice("website-dev-mengto-collection"))
        self.assertIn("`command.md` was turned into a skill", notice("website-dev-interface-guidelines"))
        self.assertNotIn("Demo pages", notice("website-dev-one"))
        self.assertNotIn("command.md", notice("website-dev-one"))


class GeneratedFiles(unittest.TestCase):
    PER_PLUGIN = {"website-dev-one": FAKE_SKILLS, "website-dev-two": []}
    CATALOG = [{"plugin": "website-dev-one", "skill": "alpha"}]

    @with_fake_config
    def test_marketplace_lists_every_plugin_and_the_skill_total(self) -> None:
        market = json.loads(build.marketplace_json(343))
        self.assertEqual(market["name"], "mk")
        self.assertIn("343 open-source skills", market["description"])
        self.assertEqual([(p["name"], p["source"], p["category"]) for p in market["plugins"]],
                         [("website-dev-one", "./plugins/website-dev-one", "Motion"), ("website-dev-two", "./plugins/website-dev-two", "MCP")])
        self.assertEqual(market["plugins"][0], {"name": "website-dev-one", "source": "./plugins/website-dev-one", "description": "One: Pages.",
                                                "version": "9.9.9", "category": "Motion"})

    @with_fake_config
    def test_catalog_counts_the_skills_of_each_plugin(self) -> None:
        catalog = json.loads(build.catalog_json(self.PER_PLUGIN, self.CATALOG, 2))
        self.assertEqual((catalog["version"], catalog["repository"], catalog["total_skills"]), ("9.9.9", "https://github.com/o/r", 2))
        self.assertEqual([(p["name"], p["skills"]) for p in catalog["plugins"]], [("website-dev-one", 2), ("website-dev-two", 0)])
        self.assertEqual(catalog["plugins"][0], {"name": "website-dev-one", "title": "One", "author": "Ann", "license": "MIT (see file)",
                                                 "upstream": "ann/one + bob/two", "skills": 2})
        self.assertEqual(catalog["skills"], self.CATALOG)

    def test_the_json_files_keep_non_ascii_text_as_it_is_not_as_u_escapes(self) -> None:
        # the files are read by people and diffed in git: "Zoë" must not be written as "Zo\u00eb". catalog.json was the only one tested
        plugin = dict(FAKE_PLUGINS[0], author="Zoë", title="Ünï", best_for="Café pages.")
        with mock.patch.multiple(build, CFG={"packager": "Pack Er", "plugins": [plugin]}, REPO="o/r", REPO_URL="https://github.com/o/r",
                                 MARKET="mk", BUNDLE="bundle-x", VERSION="9.9.9"):
            manifest = build.plugin_meta(plugin, FAKE_SKILLS)["plugins/website-dev-one/.claude-plugin/plugin.json"]
            market = build.marketplace_json(2)
        self.assertEqual(json.loads(manifest)["author"], {"name": "Zoë"})
        self.assertIn('"author": {\n    "name": "Zoë"\n  }', manifest)
        self.assertIn("Ünï: Café pages.", market)
        for text in (manifest, market):
            self.assertNotIn("\\u", text)

    @with_fake_config
    def test_skills_doc_skips_plugins_without_skills_and_marks_manual_ones(self) -> None:
        doc = build.skills_doc(self.PER_PLUGIN, 2)
        self.assertTrue(doc.startswith("# Full skill catalog (2 skills)"))
        self.assertIn("## website-dev-one (2)", doc)
        self.assertIn("\nBy Ann · MIT (see file) · source: ann/one + bob/two\n", doc)
        self.assertNotIn("website-dev-two", doc)
        self.assertIn("- **`beta`** (run by name only): Only by name.", doc)
        self.assertIn("- **`alpha`**: Does a | b. More text.", doc)  # the full description, not escaped, not cut

    @with_fake_config
    def test_the_intro_explains_run_by_name_and_a_plugin_without_skills_only_when_there_is_one(self) -> None:
        intro = build.skills_doc(self.PER_PLUGIN, 2).split("\n## ")[0]
        self.assertIn('A skill marked "(run by name only)" is never started by Claude on its own, so call it by name.', intro)
        self.assertIn("A plugin without skills (a connector) has no section below.", intro)
        every_plugin_has_skills = {"website-dev-one": FAKE_SKILLS, "website-dev-two": FAKE_SKILLS[:1]}
        intro = build.skills_doc(every_plugin_has_skills, 3).split("\n## ")[0]
        self.assertIn("run by name only", intro)
        self.assertNotIn("without skills", intro)

    @with_fake_config
    def test_generated_files_covers_every_plugin_and_the_three_shared_files(self) -> None:
        files = build.generated_files(self.PER_PLUGIN, self.CATALOG, 2)
        self.assertEqual(len(files), 3 * len(FAKE_PLUGINS) + 3)
        for shared in (".claude-plugin/marketplace.json", "catalog.json", "docs/SKILLS.md"):
            self.assertIn(shared, files)
        self.assertNotIn("README.md", files)  # the main README needs dist/, so readme.py writes it


class ZipDir(unittest.TestCase):
    def test_paths_are_relative_and_junk_folders_and_files_are_left_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "plugin")
            for rel in ("LICENSE", "skills/a/SKILL.md", ".git/config", "node_modules/m/index.js", "skills/a/__pycache__/x.pyc", ".DS_Store", "skills/a/.DS_Store"):
                write(os.path.join(src, rel), "x")
            dest = os.path.join(tmp, "out.plugin")
            build.zip_dir(src, dest)
            with zipfile.ZipFile(dest) as z:
                names = sorted(z.namelist())
        self.assertEqual(names, ["LICENSE", os.path.join("skills", "a", "SKILL.md")])


class RunBuildAsAProgram(unittest.TestCase):
    """main() and the command line, run as `python3 scripts/build.py ...` on a one-plugin repository made in a temporary
    folder (copies of build.py and readme.py beside a made-up plugins.json), so the real repository is never touched."""

    CONFIG = {"repo": "o/r", "marketplace": "mk", "bundle": "website-dev-skills", "version": "1.2.3", "packager": "Pack Er",
              "plugins": [dict(FULL_PLUGIN, name="website-dev-one", title="One", author="Ann", license="MIT",
                               upstream="ann/one", best_for="Pages.", category="Motion", samples=["Try A."])]}

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        here = os.path.dirname(os.path.abspath(__file__))
        for name in ("build.py", "readme.py"):
            os.makedirs(os.path.join(self.root, "scripts"), exist_ok=True)
            shutil.copy(os.path.join(here, name), os.path.join(self.root, "scripts", name))
        self.put("scripts/plugins.json", json.dumps(self.CONFIG))
        self.put("scripts/install-claude-code.sh", 'ALL="one"\n')
        self.put("scripts/install-claude-code.ps1", '$All = @("one")\n')
        self.put("LICENSE", "MIT")
        self.put("THIRD_PARTY_NOTICES.md", "Notices.")
        self.put("plugins/website-dev-one/LICENSE", "MIT")
        self.put("plugins/website-dev-one/skills/alpha/SKILL.md", skill_md("alpha", "Does alpha. More."))

    def put(self, rel: str, text: str) -> None:
        write(os.path.join(self.root, *rel.split("/")), text)

    def tree(self) -> dict[str, bytes]:
        found: dict[str, bytes] = {}
        for folder, _, files in os.walk(self.root):
            for name in files:
                with open(os.path.join(folder, name), "rb") as f:
                    found[os.path.relpath(os.path.join(folder, name), self.root)] = f.read()
        return found

    def run_build(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-B", os.path.join("scripts", "build.py"), *args], cwd=self.root,
                              capture_output=True, text=True, encoding="utf-8")

    def test_help_prints_the_usage_and_writes_nothing(self) -> None:
        before = self.tree()
        result = self.run_build("--help")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("Build website-dev-skills."), result.stdout)
        self.assertIn("python3 scripts/build.py --check", result.stdout)
        self.assertEqual(self.tree(), before)

    def test_an_unknown_argument_stops_instead_of_rebuilding(self) -> None:
        before = self.tree()
        result = self.run_build("--chek")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unknown argument: --chek", result.stderr)
        self.assertEqual(self.tree(), before)

    def test_check_reports_what_is_out_of_date_and_writes_nothing(self) -> None:
        before = self.tree()
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Validation passed: 1 plugins, 1 skills.", result.stdout)
        self.assertIn("Out of date: the next build rewrites plugins/website-dev-one/.claude-plugin/plugin.json", result.stdout)
        self.assertEqual(self.tree(), before)

    def test_a_validation_problem_stops_the_build_before_it_writes_anything(self) -> None:
        self.put("plugins/website-dev-one/skills/alpha/SKILL.md", skill_md("alpha", "has <b> tags"))
        before = self.tree()
        result = self.run_build()
        self.assertEqual(result.returncode, 1)
        self.assertIn("website-dev-one/alpha: description cannot contain XML tags", result.stdout)
        self.assertEqual(self.tree(), before)

    def test_a_plugin_without_a_key_the_build_reads_is_reported_before_anything_else(self) -> None:
        config = json.loads(json.dumps(self.CONFIG))
        del config["plugins"][0]["category"]
        self.put("scripts/plugins.json", json.dumps(config))
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/plugins.json: plugin website-dev-one has no category", result.stdout)

    def test_an_install_script_list_that_does_not_match_plugins_json_fails_the_check(self) -> None:
        self.put("scripts/install-claude-code.sh", 'ALL="one two"\n')
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/install-claude-code.sh: lists two, which scripts/plugins.json does not have", result.stdout)

    def test_folders_the_build_skips_are_named_without_failing(self) -> None:
        self.put("plugins/website-dev-new/README.md", "a plugin nobody listed")
        self.put("plugins/website-dev-one/skills/notes/notes.md", "no SKILL.md here")
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Not built: plugins/website-dev-new (not in scripts/plugins.json, so not in the marketplace or dist/).", result.stdout)
        self.assertIn("Not a skill: plugins/website-dev-one/skills/notes (no SKILL.md, so it is not validated or bundled "
                      "and Claude does not load it).", result.stdout)

    def add_second_plugin(self, skill: str) -> None:
        config = json.loads(json.dumps(self.CONFIG))
        config["plugins"].append(dict(config["plugins"][0], name="website-dev-two"))
        self.put("scripts/plugins.json", json.dumps(config))
        self.put("scripts/install-claude-code.sh", 'ALL="one two"\n')
        self.put("scripts/install-claude-code.ps1", '$All = @("one","two")\n')
        self.put("plugins/website-dev-two/LICENSE", "MIT")
        self.put(f"plugins/website-dev-two/skills/{skill}/SKILL.md", skill_md(skill))

    def test_a_skill_name_used_by_two_plugins_and_a_missing_licence_are_reported_together(self) -> None:
        self.add_second_plugin("alpha")
        os.remove(os.path.join(self.root, "plugins", "website-dev-two", "LICENSE"))
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("plugins/website-dev-two: LICENSE file is missing", result.stdout)
        self.assertIn("skill names repeat across plugins (the bundle needs unique names): alpha", result.stdout)

    def test_a_missing_file_the_bundle_copies_fails_the_check(self) -> None:
        os.remove(os.path.join(self.root, "THIRD_PARTY_NOTICES.md"))
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("THIRD_PARTY_NOTICES.md: missing (the all-in-one bundle includes a copy of it)", result.stdout)

    def test_check_names_six_out_of_date_files_and_counts_the_rest(self) -> None:
        self.add_second_plugin("beta")   # 3 files per plugin and 3 shared ones: 9 in all
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertRegex(result.stdout, r"Out of date: the next build rewrites (\S+, ){5}\S+ and 3 more\. Run ")

    def test_check_with_exactly_six_out_of_date_files_names_them_all_and_counts_no_rest(self) -> None:
        result = self.run_build("--check")   # one plugin: its three files plus marketplace.json, catalog.json and docs/SKILLS.md
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertRegex(result.stdout, r"Out of date: the next build rewrites (\S+, ){5}\S+\. Run ")
        self.assertIn(". Run python3 scripts/build.py (it also rebuilds README.md and dist/).", result.stdout)
        self.assertNotIn(" more", result.stdout)

    def test_a_full_build_writes_every_generated_file_and_the_two_archives(self) -> None:
        result = self.run_build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Built 2 .plugin files in dist/ (1 skills in website-dev-skills.plugin).", result.stdout)
        for rel in ("plugins/website-dev-one/.claude-plugin/plugin.json", "plugins/website-dev-one/README.md",
                    "plugins/website-dev-one/NOTICE.md", ".claude-plugin/marketplace.json", "catalog.json", "docs/SKILLS.md", "README.md"):
            self.assertTrue(os.path.isfile(os.path.join(self.root, rel)), rel)
        self.assertFalse(os.path.exists(os.path.join(self.root, "build")), "the scratch folder is removed")
        with zipfile.ZipFile(os.path.join(self.root, "dist", "website-dev-one.plugin")) as z:
            self.assertIn("skills/alpha/SKILL.md", z.namelist())
            self.assertIn("NOTICE.md", z.namelist())
        with zipfile.ZipFile(os.path.join(self.root, "dist", "website-dev-skills.plugin")) as z:
            self.assertEqual(sorted(z.namelist()), [".claude-plugin/plugin.json", "LICENSE", "README.md", "THIRD_PARTY_NOTICES.md",
                                                    "licenses/website-dev-one.LICENSE", "licenses/website-dev-one.NOTICE.md", "skills/alpha/SKILL.md"])
        # what the build wrote is what --check expects, so it has nothing left to report
        again = self.run_build("--check")
        self.assertEqual(again.returncode, 0)
        self.assertNotIn("Out of date", again.stdout)


if __name__ == "__main__":
    unittest.main()
