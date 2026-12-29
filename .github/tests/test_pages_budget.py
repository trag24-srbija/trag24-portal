"""Build the Pages entry point against a small real git fixture."""
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build_pages.py"
spec = importlib.util.spec_from_file_location("build_pages", SCRIPT)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def files_from(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts
    }


class PagesBudgetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / "src"
        self.src.mkdir()
        self.write("index.html", "<html>homepage</html>")
        self.write("news.json", '{"articles":[]}')
        self.write("analize.html", '<a class="weather-link" href="./vreme.html">Vreme</a>')
        self.write("analize.json", json.dumps({"analize": [
            {"id": "ai-0000000000000001", "status": "objavljeno", "naslov": "Analiza", "datum": "2026-12-01", "kategorija": "Ekonomija"}
        ]}))
        self.write("CNAME", "www.trag24.rs")
        self.write("analize-feed.xml", "<rss/>")
        self.write("analize-story-feed.xml", "<rss/>")
        self.write("analiza/ai-0000000000000001.html", '<link rel="canonical" href="https://www.trag24.rs/analiza/ai-0000000000000001.html">')
        self.write("assets/retained.svg", "<svg/>")
        self.write(".ignored", "not public")
        self.write("_config.yml", "not public")
        (self.src / "slike").mkdir()
        Image.new("RGB", (900, 600), "#101d30").save(self.src / "slike/ai-0000000000000001.png")
        Image.frombytes("RGB", (400, 400), random.Random(7).randbytes(400 * 400 * 3)).save(
            self.src / "slike/ai-0000000000000002-story.png")
        self.git("init", "-q")
        self.git("add", ".")
        self.original = files_from(self.src)
        self.fixed = sum(
            p.stat().st_size for p in self.src.rglob("*") if p.is_file()
            and not any(x.startswith(".") for x in p.relative_to(self.src).parts)
            and p.name != "_config.yml"
            and not build.GENERATED.fullmatch(p.relative_to(self.src).as_posix())
        )
        self.old_floor_budget = build.STAGING_RESERVE + self.fixed + 2 * build.MIN_IMAGE

    def write(self, name, value):
        dst = self.src / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(value, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.src), *args], check=True, capture_output=True)

    def run_stage(self, name, budget, ok=True):
        output = self.root / name
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--source", str(self.src), "--output", str(output),
             "--budget", str(budget), "--cache", str(self.root / "cache")],
            capture_output=True, text=True
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(files_from(self.src), self.original)
        return output, result

    def test_limit_old_thresholds_and_floor(self):
        reserve = build.STAGING_RESERVE
        self.assertEqual(reserve, 30_000_000)
        self.assertEqual(build.DEFAULT_BUDGET, 850_000_000)
        self.assertEqual(build.per_image_limit(1, 0), 425_000)
        self.assertEqual(build.per_image_limit(4, 0, reserve + 4 * 100_000), 100_000)
        self.assertEqual(build.per_image_limit(4, 0, reserve + 4 * 100_000 - 1), 75_000)
        self.assertEqual(build.per_image_limit(4, 0, reserve + 4 * 75_000), 75_000)
        self.assertEqual(build.per_image_limit(4, 0, reserve + 4 * 75_000 - 1), 75_000)
        with self.assertRaises(ValueError):
            build.per_image_limit(2, 100, reserve + 99)

    def test_real_stage_floor_fallback_keeps_urls_and_bytes(self):
        old_threshold, _ = self.run_stage("old-threshold", self.old_floor_budget)
        fallback, result = self.run_stage("fallback", self.old_floor_budget - 1)
        self.assertIn("Conservative image estimate exceeds", result.stdout)
        self.assertEqual(files_from(old_threshold), files_from(fallback))
        staged = files_from(fallback)
        for path in self.original:
            if path not in (".ignored", "_config.yml"):
                self.assertIn(path, staged)
        self.assertIn("arhiva-analiza/index.html", staged)
        self.assertIn("arhiva-analiza/2026-12/1.html", staged)
        for name in ("slike/ai-0000000000000001.png", "slike/ai-0000000000000002-story.png"):
            self.assertLessEqual((fallback / name).stat().st_size, 75_000)
            self.assertTrue(build.valid_png(fallback / name))
        self.assertEqual(staged["slike/ai-0000000000000001.png"], self.original["slike/ai-0000000000000001.png"])
        self.assertEqual(staged["assets/retained.svg"], self.original["assets/retained.svg"])

    def test_real_size_exact_reserve_and_archive_overflow_fail_closed(self):
        baseline, _ = self.run_stage("baseline", self.old_floor_budget)
        total = sum(p.stat().st_size for p in baseline.rglob("*") if p.is_file())
        actual_budget = build.STAGING_RESERVE + total
        exact, _ = self.run_stage("exact", actual_budget)
        self.assertEqual(files_from(exact), files_from(baseline))
        rejected, result = self.run_stage("overflow", actual_budget - 1, ok=False)
        self.assertTrue((rejected / "arhiva-analiza/index.html").is_file())
        self.assertIn("after reserving 30,000,000 bytes", result.stderr)
        self.assertNotIn("Staged ", result.stdout)

    def test_real_size_overflow_before_archive(self):
        rejected, result = self.run_stage("pre-archive-overflow", build.STAGING_RESERVE + self.fixed, ok=False)
        self.assertTrue((rejected / "slike/ai-0000000000000001.png").is_file())
        self.assertFalse((rejected / "arhiva-analiza").exists())
        self.assertIn("after reserving 30,000,000 bytes", result.stderr)

    def test_hard_limit_unchanged(self):
        dest = self.root / "hard"
        dest.mkdir()
        (dest / "one").write_bytes(b"12345")
        with self.assertRaisesRegex(ValueError, "at or above"):
            build.checked_staging_size(dest, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
