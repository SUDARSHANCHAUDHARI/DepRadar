#!/usr/bin/env python3
"""Tests for dep_radar.py. Run: python3 -m unittest test_dep_radar"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dep_radar


class JsonForScriptTest(unittest.TestCase):
    def test_no_script_breakout(self):
        evil = "</script><script>alert(1)</script>"
        out = dep_radar.json_for_script([{"lib": evil, "v": "a&b>c"}])
        self.assertNotIn("<", out)
        self.assertNotIn(">", out)
        self.assertNotIn("&", out)
        self.assertEqual(json.loads(out), [{"lib": evil, "v": "a&b>c"}])


class CleanTest(unittest.TestCase):
    def test_strips_ansi_and_newlines(self):
        self.assertEqual(dep_radar.clean("a\x1b[2Jb\nc\x9bd"), "a[2Jbcd")


class ParsePackageJsonTest(unittest.TestCase):
    def test_non_object_json_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            fp = Path(d) / "package.json"
            fp.write_text("[1, 2]")
            self.assertEqual(dep_radar.parse_package_json(fp), {})

    def test_reads_deps(self):
        with tempfile.TemporaryDirectory() as d:
            fp = Path(d) / "package.json"
            fp.write_text('{"dependencies": {"x": "^1.2.3"}, "devDependencies": {"y": "~2.0.0"}}')
            self.assertEqual(dep_radar.parse_package_json(fp), {"npm:x": "1.2.3", "npm:y": "2.0.0"})


class RenderHtmlTest(unittest.TestCase):
    def test_hostile_name_stays_inside_script_and_no_open(self):
        evil = "npm:</script><img src=x onerror=alert(1)>"
        libs = {evil: {"1.0": {"r1"}, "2.0": {"r2"}}}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(dep_radar, "HERE", Path(d)), \
                mock.patch.object(dep_radar.subprocess, "run") as run:
            dep_radar.render_html(libs, Path(d), open_after=False)
            html = (Path(d) / "dep-report.html").read_text(encoding="utf-8")
        run.assert_not_called()
        self.assertEqual(html.count("</script>"), 1)
        self.assertNotIn("<img", html)


if __name__ == "__main__":
    unittest.main()
