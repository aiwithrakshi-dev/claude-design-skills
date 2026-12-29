"""Tests for main() in scripts/build.py, run on a throwaway repository: what ends up in the all-in-one bundle and in
dist/, and that --check and a failed validation write nothing. test_build.py covers the helpers. Run from the repository
root:

    python3 -m unittest discover -s scripts -p "test_*.py"

The settings build.py reads at import (its folders and plugins.json) are pointed at a temporary folder. The install
scripts and README.md have their own tests, so their two steps are stubbed.
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from typing import Any
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import readme  # noqa: E402


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def entry(short: str) -> dict[str, Any]:
    return {"name": f"website-dev-{short}", "title": short, "author": "A", "license": "MIT", "upstream": "a/b",
            "best_for": "Testing.", "category": "UI", "samples": ["Try it."]}


class Main(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        alpha = os.path.join(self.root, "plugins", "website-dev-alpha")
        write(os.path.join(alpha, "LICENSE"), "MIT")
        for name in ("one", "two"):
            write(os.path.join(alpha, "skills", name, "SKILL.md"), f"---\nname: {name}\ndescription: Does {name}.\n---\nBody.\n")
        write(os.path.join(self.root, "plugins", "website-dev-shadcn-mcp", ".mcp.json"), "{}")   # a connector: no skills, no LICENSE
        for rel in build.BUNDLE_ROOT_FILES:
            write(os.path.join(self.root, rel), rel)
        cfg = {**build.CFG, "plugins": [entry("alpha"), entry("shadcn-mcp")]}
        for target, name, value in (
                (build, "ROOT", self.root), (build, "CFG", cfg), (build, "PLUGINS_DIR", os.path.join(self.root, "plugins")),
                (build, "DIST", os.path.join(self.root, "dist")), (build, "BUILD", os.path.join(self.root, "build")),
                (build, "CHECK_ONLY", False), (build, "install_script_errors", lambda: []),
                (readme, "write_readme", mock.Mock())):
            patch: Any = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_main(self) -> tuple[Any, str]:
        """(exit code or None, what was printed)."""
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            try:
                build.main()
            except SystemExit as e:
                return e.code, out.getvalue()
        return None, out.getvalue()

    def listing(self) -> list[str]:
        """Every file under the temporary repository, as paths from its root."""
        return sorted(os.path.relpath(os.path.join(r, f), self.root) for r, _, fs in os.walk(self.root) for f in fs)

    def zipped(self, name: str) -> set[str]:
        with zipfile.ZipFile(os.path.join(self.root, "dist", name + ".plugin")) as z:
            return set(z.namelist())

    def test_dist_holds_one_archive_per_plugin_and_the_bundle(self) -> None:
        code, out = self.run_main()
        self.assertIsNone(code, out)
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "dist"))),
                         sorted(["website-dev-alpha.plugin", "website-dev-shadcn-mcp.plugin", build.BUNDLE + ".plugin"]))
        self.assertIn("2 skills in " + build.BUNDLE, out)

    def test_the_bundle_takes_the_skills_licences_and_root_files_but_not_the_connector(self) -> None:
        self.run_main()
        names = self.zipped(build.BUNDLE)
        for wanted in ("skills/one/SKILL.md", "skills/two/SKILL.md", "licenses/website-dev-alpha.LICENSE",
                       "licenses/website-dev-alpha.NOTICE.md", ".claude-plugin/plugin.json", "README.md", *build.BUNDLE_ROOT_FILES):
            self.assertIn(wanted, names)
        self.assertNotIn(".mcp.json", names)
        self.assertIn(".mcp.json", self.zipped("website-dev-shadcn-mcp"))

    def test_the_bundle_manifest_and_readme_name_it_and_count_the_skills_it_holds(self) -> None:
        # build.py writes these two by hand, apart from generated_files(), so no committed file pins them
        self.run_main()
        held = [n for n in self.zipped(build.BUNDLE) if n.startswith("skills/") and n.endswith("/SKILL.md")]
        self.assertEqual(len(held), 2)
        with zipfile.ZipFile(os.path.join(self.root, "dist", build.BUNDLE + ".plugin")) as z:
            manifest = json.loads(z.read(".claude-plugin/plugin.json").decode("utf-8"))
            bundle_readme = z.read("README.md").decode("utf-8")
        self.assertEqual((manifest["name"], manifest["version"], manifest["license"]), (build.BUNDLE, build.VERSION, "MIT"))
        self.assertEqual(manifest["author"], {"name": build.CFG["packager"]})
        self.assertEqual((manifest["homepage"], manifest["repository"]), (build.REPO_URL, build.REPO_URL))
        self.assertTrue(manifest["keywords"] and all(isinstance(k, str) and k for k in manifest["keywords"]))
        self.assertIn(f"pack: {len(held)} skills ", manifest["description"])
        self.assertIn(f"All {len(held)} skills from {build.REPO_URL} in one plugin.", bundle_readme)

    def test_the_bundle_manifest_keeps_non_ascii_text_as_it_is(self) -> None:
        # the bundle's plugin.json is written by build.py itself (not by plugin_meta): "Zoë" must not become "Zo\u00eb"
        with mock.patch.dict(build.CFG, {"packager": "Zoë"}):
            self.run_main()
        with zipfile.ZipFile(os.path.join(self.root, "dist", build.BUNDLE + ".plugin")) as z:
            text = z.read(".claude-plugin/plugin.json").decode("utf-8")
        self.assertIn('"author": {\n    "name": "Zoë"\n  }', text)
        self.assertNotIn("\\u", text)

    def test_the_readme_is_written_after_the_bundle_is_zipped_from_the_config_and_the_skill_counts(self) -> None:
        # README.md's headline and download table print these numbers and the bundle's size; test_build.py regenerates the README
        # with its own call, so nothing else pins the call build.py makes
        bundle = os.path.join(self.root, "dist", build.BUNDLE + ".plugin")
        zipped_first: list[bool] = []
        write_readme: Any = readme.write_readme   # the Mock that setUp put there
        write_readme.side_effect = lambda *args: zipped_first.append(os.path.isfile(bundle))
        self.run_main()
        write_readme.assert_called_once()
        root, cfg, per_plugin, total, bundle_count = write_readme.call_args.args
        self.assertEqual((root, cfg), (self.root, build.CFG))
        self.assertEqual({name: [s["name"] for s in skills] for name, skills in per_plugin.items()},
                         {"website-dev-alpha": ["one", "two"], "website-dev-shadcn-mcp": []})
        self.assertEqual((total, bundle_count), (2, 2))
        self.assertEqual(zipped_first, [True])

    def test_a_build_folder_left_by_an_interrupted_build_is_cleared_first(self) -> None:
        # The bundle is assembled in build/: a folder left there by a build that was stopped half way must neither make
        # the next build fail (os.makedirs of .claude-plugin raised FileExistsError) nor leak its files into the archive.
        left = os.path.join(self.root, "build", build.BUNDLE)
        write(os.path.join(left, "stale.txt"), "left over")
        os.makedirs(os.path.join(left, ".claude-plugin"))
        code, out = self.run_main()
        self.assertIsNone(code, out)
        self.assertNotIn("stale.txt", self.zipped(build.BUNDLE))
        self.assertFalse(os.path.exists(os.path.join(left, "stale.txt")))

    def test_a_licenses_folder_in_a_plugin_is_not_taken_for_a_licence_file(self) -> None:
        # REUSE-style plugins keep their texts in LICENSES/MIT.txt: the bundle copies LICENSE and LICENSE-* files, not folders
        write(os.path.join(self.root, "plugins", "website-dev-alpha", "LICENSES", "MIT.txt"), "MIT text")
        write(os.path.join(self.root, "plugins", "website-dev-alpha", "LICENSE-APACHE"), "Apache text")
        code, out = self.run_main()
        self.assertIsNone(code, out)        # was an IsADirectoryError from shutil.copy
        names = self.zipped(build.BUNDLE)
        self.assertIn("licenses/website-dev-alpha.LICENSE-APACHE", names)
        self.assertFalse([n for n in names if "LICENSES" in n])

    def test_a_build_replaces_dist_so_the_archive_of_a_dropped_plugin_does_not_stay(self) -> None:
        # a plugin taken out of plugins.json would otherwise keep shipping its old .plugin file from dist/
        write(os.path.join(self.root, "dist", "website-dev-dropped.plugin"), "an archive from an earlier build")
        code, out = self.run_main()
        self.assertIsNone(code, out)
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "dist"))),
                         sorted(["website-dev-alpha.plugin", "website-dev-shadcn-mcp.plugin", build.BUNDLE + ".plugin"]))

    def test_the_scratch_build_folder_is_removed(self) -> None:
        self.run_main()
        self.assertFalse(os.path.exists(os.path.join(self.root, "build")))

    def test_check_writes_nothing_and_names_what_a_build_would_change(self) -> None:
        before = self.listing()
        with mock.patch.object(build, "CHECK_ONLY", True):
            code, out = self.run_main()
        self.assertIsNone(code, out)
        self.assertIn("Out of date", out)
        self.assertEqual(self.listing(), before)

    def test_check_names_at_most_six_stale_files_so_a_seventh_is_counted_not_dropped(self) -> None:
        # six are named; with seven the message must say "and 1 more", not list six and say nothing of the seventh
        names = [f"f{i}.md" for i in range(7)]
        with mock.patch.object(build, "CHECK_ONLY", True), mock.patch.object(build, "out_of_date", return_value=names):
            code, out = self.run_main()
        self.assertIsNone(code, out)
        self.assertIn("rewrites f0.md, f1.md, f2.md, f3.md, f4.md, f5.md and 1 more. Run ", out)
        self.assertNotIn("f6.md", out)
        with mock.patch.object(build, "CHECK_ONLY", True), mock.patch.object(build, "out_of_date", return_value=names[:6]):
            code, out = self.run_main()
        self.assertIn("rewrites f0.md, f1.md, f2.md, f3.md, f4.md, f5.md. Run ", out)   # exactly six: all named, no tail

    def test_a_skill_that_fails_validation_stops_the_build_before_it_writes(self) -> None:
        write(os.path.join(self.root, "plugins", "website-dev-alpha", "skills", "two", "SKILL.md"),
              "---\nname: other\ndescription: Does two.\n---\n")
        before = self.listing()
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("VALIDATION FAILED", out)
        self.assertEqual(self.listing(), before)

    def test_a_plugin_folder_that_is_listed_but_missing_stops_the_build(self) -> None:
        shutil.rmtree(os.path.join(self.root, "plugins", "website-dev-alpha"))
        before = self.listing()
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("missing plugin folder: plugins/website-dev-alpha", out)
        self.assertEqual(self.listing(), before)

    def test_a_plugin_without_a_licence_stops_the_build_but_the_connector_needs_none(self) -> None:
        os.remove(os.path.join(self.root, "plugins", "website-dev-alpha", "LICENSE"))
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("plugins/website-dev-alpha: LICENSE file is missing", out)
        self.assertNotIn("website-dev-shadcn-mcp: LICENSE", out)


if __name__ == "__main__":
    unittest.main()
