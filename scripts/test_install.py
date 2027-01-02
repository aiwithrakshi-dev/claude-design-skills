"""Tests for scripts/install-claude-code.sh: its --help, how it reads plugin names, and what it does when a step fails; and for
scripts/install-claude-code.ps1, which cannot be run without PowerShell, a check that the names typed at its top are plugins.json's.
Run from the repository root:

    python3 -m unittest discover -s scripts -p "test_*.py"

The script is run with bash against a stand-in `claude` command that only writes its arguments to a log (and fails on the
command lines a test names), so nothing is installed and Claude Code is not needed. The tests are skipped where there is
no bash (Windows without Git Bash or WSL). Only the standard library is used.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "install-claude-code.sh")
BASH = shutil.which("bash")

with open(os.path.join(HERE, "plugins.json"), encoding="utf-8") as f:
    CFG = json.load(f)
SHORT_NAMES = [p["name"].replace("website-dev-", "", 1) for p in CFG["plugins"]]


@unittest.skipUnless(BASH and os.name == "posix", "needs bash")
class InstallScript(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.bin = os.path.join(self.tmp, "bin")
        self.work = os.path.join(self.tmp, "work")   # the folder the script runs in, with a file in it for the '*' test
        os.makedirs(self.bin)
        os.makedirs(self.work)
        open(os.path.join(self.work, "some-file"), "w").close()
        self.log = os.path.join(self.tmp, "calls.log")
        stub = os.path.join(self.bin, "claude")
        with open(stub, "w", encoding="utf-8") as f:
            # Builtins only, because the tests give the script a PATH that holds nothing but this folder.
            f.write(f'#!{BASH}\nprintf "%s\\n" "$*" >> "$STUB_LOG"\ncase "|$STUB_FAIL|" in *"|$*|"*) exit 1 ;; esac\n')
        os.chmod(stub, os.stat(stub).st_mode | stat.S_IXUSR)

    def run_script(self, *args: str, claude: bool = True, fail: tuple[str, ...] = ()) -> tuple[int, str, str, list[str]]:
        """Run the script; return (exit status, stdout, stderr, the arguments of each `claude` call, in order)."""
        path = self.bin if claude else os.path.join(self.tmp, "empty")
        os.makedirs(path, exist_ok=True)
        env = {"PATH": path, "STUB_LOG": self.log, "STUB_FAIL": "|".join(fail)}
        assert BASH   # the class is skipped without bash
        result = subprocess.run([BASH, SCRIPT, *args], cwd=self.work, env=env, capture_output=True, text=True, encoding="utf-8")
        calls: list[str] = []
        if os.path.exists(self.log):
            with open(self.log, encoding="utf-8") as f:
                calls = f.read().splitlines()
        return result.returncode, result.stdout, result.stderr, calls

    def installs(self, calls: list[str]) -> list[str]:
        """The plugin@marketplace names of the `claude plugin install` lines."""
        return [c.split()[-1] for c in calls if c.startswith("plugin install ")]

    def test_help_lists_the_plugin_names_and_needs_neither_claude_code_nor_a_marketplace(self) -> None:
        for flag in ("--help", "-h"):
            status, out, err, calls = self.run_script(flag, claude=False)
            self.assertEqual((status, err, calls), (0, "", []), flag)
            self.assertTrue(out.startswith("Usage: bash scripts/install-claude-code.sh"), out)
            self.assertIn("Plugins: " + " ".join(SHORT_NAMES), out)

    def test_help_wins_over_the_other_names(self) -> None:
        status, out, err, calls = self.run_script("gsap", "--help", "no-such-plugin")
        self.assertEqual((status, err, calls), (0, "", []))
        self.assertIn("Usage:", out)

    def test_without_claude_code_it_says_so_and_stops(self) -> None:
        status, out, err, calls = self.run_script(claude=False)
        self.assertEqual(status, 1)
        self.assertIn("Claude Code is not installed", err)
        self.assertEqual(out, "")

    def test_no_names_installs_every_plugin_of_plugins_json_from_its_marketplace(self) -> None:
        status, out, err, calls = self.run_script()
        self.assertEqual(status, 0, err)
        self.assertEqual(calls[0], "plugin marketplace add " + CFG["repo"])
        self.assertEqual(sorted(self.installs(calls)), sorted(f"{p['name']}@{CFG['marketplace']}" for p in CFG["plugins"]))
        self.assertIn("Done.", out)

    def test_short_and_full_names_install_the_same_plugin_in_the_order_given(self) -> None:
        status, out, err, calls = self.run_script("ui-polish", "website-dev-gsap")
        self.assertEqual(status, 0, err)
        self.assertEqual(self.installs(calls), [f"website-dev-ui-polish@{CFG['marketplace']}", f"website-dev-gsap@{CFG['marketplace']}"])

    def test_a_plugin_named_twice_is_installed_once(self) -> None:
        status, out, err, calls = self.run_script("gsap", "website-dev-gsap", "gsap")
        self.assertEqual(status, 0, err)
        self.assertEqual(self.installs(calls), [f"website-dev-gsap@{CFG['marketplace']}"])

    def test_an_unknown_name_is_shown_as_typed_and_nothing_is_installed(self) -> None:
        status, out, err, calls = self.run_script("gsap", "website-dev-nope")
        self.assertEqual(status, 1)
        self.assertIn("Unknown plugin: website-dev-nope\n", err)
        self.assertIn("Usage:", err)
        self.assertEqual(calls, [])   # even the valid first name waits until every name is checked

    def test_a_star_is_a_name_not_a_pattern_for_the_files_in_the_current_folder(self) -> None:
        status, out, err, calls = self.run_script("*")
        self.assertEqual(status, 1)
        self.assertIn("Unknown plugin: *\n", err)
        self.assertNotIn("some-file", err)
        self.assertEqual(calls, [])

    def test_empty_names_do_not_fall_back_to_installing_everything(self) -> None:
        for args in (("",), ("", ""), ("  ",)):
            status, out, err, calls = self.run_script(*args)
            self.assertEqual((status, out, calls), (1, "", []), args)
            self.assertIn("is empty, so nothing was installed", err)

    def test_an_empty_name_among_good_ones_stops_before_anything_is_installed(self) -> None:
        # `install-claude-code.sh gsap "$PLUGIN"` with PLUGIN unset used to install gsap alone and say nothing about the other name
        for args in (("gsap", ""), ("", "gsap"), ("gsap", "  ", "ui-polish")):
            status, out, err, calls = self.run_script(*args)
            self.assertEqual((status, out, calls), (1, "", []), args)
            self.assertIn("is empty, so nothing was installed", err)

    def test_an_empty_name_is_answered_with_the_usage_on_stderr(self) -> None:
        # like an unknown name, so the person sees what to type; nothing goes to stdout
        status, out, err, calls = self.run_script("gsap", "")
        self.assertEqual((status, out, calls), (1, "", []))
        self.assertTrue(err.startswith("A plugin name given is empty, so nothing was installed.\nUsage: bash scripts/install-claude-code.sh"), err)
        self.assertIn("Plugins: " + " ".join(SHORT_NAMES), err)

    def test_it_says_what_it_is_doing_before_each_step(self) -> None:
        # the marketplace line comes first and each plugin gets its own line in the order given, ahead of that plugin's install
        status, out, err, calls = self.run_script("ui-polish", "gsap")
        self.assertEqual(status, 0, err)
        self.assertEqual(out.splitlines(), [f"Adding the marketplace {CFG['repo']} ...",
                                            "Installing website-dev-ui-polish ...",
                                            "Installing website-dev-gsap ...",
                                            "Done. Start a new Claude Code session (or run /reload-plugins) to use the skills."])
        self.assertEqual(calls[0], "plugin marketplace add " + CFG["repo"])

    def test_a_marketplace_that_is_already_added_is_updated_instead(self) -> None:
        add = "plugin marketplace add " + CFG["repo"]
        status, out, err, calls = self.run_script("gsap", fail=(add,))
        self.assertEqual(status, 0, err)
        self.assertEqual(calls[:2], [add, "plugin marketplace update " + CFG["marketplace"]])
        self.assertEqual(self.installs(calls), [f"website-dev-gsap@{CFG['marketplace']}"])

    def test_a_marketplace_that_is_added_is_refreshed_too(self) -> None:
        # `claude plugin marketplace add` exits 0 without fetching when the marketplace is already added, so the script cannot rely on
        # add failing to reach the update: without it a plugin added to the marketplace since the first install was "not found".
        add = "plugin marketplace add " + CFG["repo"]
        status, out, err, calls = self.run_script("gsap")
        self.assertEqual(status, 0, err)
        self.assertEqual(calls[:2], [add, "plugin marketplace update " + CFG["marketplace"]])
        self.assertEqual(self.installs(calls), [f"website-dev-gsap@{CFG['marketplace']}"])

    def test_a_marketplace_that_cannot_be_added_or_updated_stops_before_any_install(self) -> None:
        status, out, err, calls = self.run_script(
            "gsap", fail=("plugin marketplace add " + CFG["repo"], "plugin marketplace update " + CFG["marketplace"]))
        self.assertEqual(status, 1)
        self.assertIn("Could not add or update the marketplace " + CFG["repo"], err)
        self.assertEqual(self.installs(calls), [])
        self.assertNotIn("Done.", out)

    def test_a_failed_install_names_the_plugin_and_stops_there(self) -> None:
        bad = f"plugin install website-dev-ui-polish@{CFG['marketplace']}"
        status, out, err, calls = self.run_script("gsap", "ui-polish", "design-taste", fail=(bad,))
        self.assertEqual(status, 1)
        self.assertIn("Could not install website-dev-ui-polish", err)
        self.assertIn("Plugins before it are installed;", err)
        self.assertEqual(self.installs(calls), [f"website-dev-gsap@{CFG['marketplace']}", f"website-dev-ui-polish@{CFG['marketplace']}"])
        self.assertNotIn("Done.", out)

    def test_a_failed_first_install_does_not_say_that_plugins_before_it_are_installed(self) -> None:
        bad = f"plugin install website-dev-gsap@{CFG['marketplace']}"
        status, out, err, calls = self.run_script("gsap", "ui-polish", fail=(bad,))
        self.assertEqual(status, 1)
        self.assertIn("Could not install website-dev-gsap (the message above says why). Nothing was installed;", err)
        self.assertNotIn("before it", err)
        self.assertEqual(self.installs(calls), [f"website-dev-gsap@{CFG['marketplace']}"])


class PowerShellScript(unittest.TestCase):
    """install-claude-code.ps1 is read as text: the repository and marketplace names typed at its top must be the ones in plugins.json
    (the .sh is covered by the tests above), and it must install from that marketplace in the form the .sh and the README use."""

    def setUp(self) -> None:
        with open(os.path.join(HERE, "install-claude-code.ps1"), encoding="utf-8") as f:
            self.text = f.read()

    def value(self, variable: str) -> str:
        """The text of `$variable = "..."` in the script."""
        m = re.search(r'^\$' + variable + r' = "([^"]*)"', self.text, re.M)
        self.assertIsNotNone(m, f"no ${variable} = \"...\" line in install-claude-code.ps1")
        assert m
        return m.group(1)

    def test_the_repository_and_marketplace_are_the_ones_in_plugins_json(self) -> None:
        self.assertEqual(self.value("Repo"), CFG["repo"])
        self.assertEqual(self.value("Market"), CFG["marketplace"])

    def test_it_adds_the_marketplace_and_installs_website_dev_plugins_from_it(self) -> None:
        self.assertIn("claude plugin marketplace add $Repo", self.text)
        self.assertIn("claude plugin marketplace update $Market", self.text)
        self.assertIn('claude plugin install "website-dev-$p@$Market"', self.text)


if __name__ == "__main__":
    unittest.main()
