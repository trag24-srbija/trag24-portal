import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, PngImagePlugin
import build_pages as pages


class LosslessPagesTests(unittest.TestCase):
    def png(self, mode="RGB", metadata=False, level=0):
        img = Image.new(mode, (128, 96))
        if mode == "P":
            img.putpalette([v for i in range(256) for v in (i, 255-i, i//2)])
            img.putdata([(i//12)%32 for i in range(128*96)])
            img.info["transparency"] = 1
        else:
            img.putdata([((i//64)%256, i%7, 128, i%256)[:len(img.getbands())]
                         for i in range(128*96)])
        out = io.BytesIO()
        kw = {}
        if metadata:
            info = PngImagePlugin.PngInfo()
            info.add_text("Description", "TRAG 24")
            info.add_itxt("Author", "Редакција")
            kw = {"pnginfo": info, "dpi": (96, 96), "icc_profile": b"test profile bytes"}
        img.save(out, format="PNG", compress_level=level, **kw)
        return out.getvalue()

    def assert_same(self, original, candidate):
        self.assertLessEqual(len(candidate), len(original))
        self.assertTrue(pages.unchanged_png(original, candidate))
        with Image.open(io.BytesIO(original)) as first, Image.open(io.BytesIO(candidate)) as second:
            self.assertEqual(first.size, second.size)
            self.assertEqual(first.mode, second.mode)
            self.assertEqual(first.info, second.info)
            self.assertEqual(first.convert("RGBA").tobytes(), second.convert("RGBA").tobytes())

    def test_rgb_rgba_palette_metadata(self):
        for mode in ("RGB", "RGBA", "P"):
            for metadata in (False, True):
                with self.subTest(mode=mode, metadata=metadata):
                    original = self.png(mode, metadata)
                    result = pages.lossless_png(original)
                    self.assert_same(original, result)
                    self.assertLess(len(result), len(original))

    def test_already_small_does_not_grow(self):
        original = self.png("P", True, level=9)
        self.assert_same(original, pages.lossless_png(original))

    def test_cold_warm_same_baseline_selection(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            cache = root/"cache"; cache.mkdir()
            source = root/"ai-0123456789abcdef.png"
            # Force original selection branch. A lower limit than the original
            # uncompressed source triggers the legacy quantization/resize, once.
            source.write_bytes(self.png("RGBA", True))
            baseline, cold, warm = (root/n for n in ("baseline.png", "cold.png", "warm.png"))
            limit = 8000
            pages.copy_page_file((source, baseline, True, limit, cache))
            pages.stage_page_file((source, cold, True, limit, cache))
            self.assert_same(baseline.read_bytes(), cold.read_bytes())
            _, _, hit = pages.stage_page_file((source, warm, True, limit, cache))
            self.assertEqual(hit, 1)
            self.assertEqual(cold.read_bytes(), warm.read_bytes())
            self.assertEqual(source.read_bytes(), self.png("RGBA", True))

    def test_wrong_cached_pixels_rejected(self):
        import hashlib
        original = self.png("RGB")
        with tempfile.TemporaryDirectory() as work:
            root = Path(work); dest = root/"dest.png"; dest.write_bytes(original)
            cached = root/("v2-lossless-"+hashlib.sha256(original).hexdigest()+".png")
            cached.write_bytes(self.png("P", level=9))
            _, hit = pages.apply_lossless(dest, root)
            self.assertEqual(hit, 0)
            self.assert_same(original, dest.read_bytes())

    def test_bad_png_kept(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work); dest = root/"dest.png"
            dest.write_bytes(b"invalid or truncated")
            self.assertEqual(pages.apply_lossless(dest, root), (0, 0))
            self.assertEqual(dest.read_bytes(), b"invalid or truncated")

    def test_fixed_file_unchanged(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work); source = root/"news.json"; dest = root/"out.json"
            source.write_bytes(b'{"articles":[]}')
            self.assertEqual(pages.stage_page_file((source, dest, False, 75000, root)), (0,0,0))
            self.assertEqual(source.read_bytes(), dest.read_bytes())


if __name__ == "__main__":
    unittest.main()
