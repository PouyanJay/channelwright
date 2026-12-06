import json
import os
import shutil
import unittest

from support import CliTestCase

try:
    from PIL import Image
except ImportError:  # Pillow is optional
    Image = None


class Generate(CliTestCase):
    def test_images_are_saved_and_the_key_stays_in_the_header(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        prompt = self.tmp / "prompt.txt"
        prompt.write_text("A glowing magenta dot among grey documents, no text")
        out = self.tmp / "art"
        code, output, err = self.run_cli(
            "image", "generate", "--prompt-file", prompt, "--out", out, "--count", "2"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(len(output["files"]), 2)
        self.assertTrue((out / "art-01.png").is_file() and (out / "art-02.png").is_file())
        call = self.state.calls("POST", "/openai/v1/images/generations")[0]
        self.assertEqual(call[3]["Authorization"], "Bearer test-key")
        body = json.loads(call[4])
        self.assertEqual(body["model"], "gpt-image-2.6-sunburst")
        self.assertEqual(body["size"], "1536x1024")
        self.assertEqual(body["n"], 2)
        self.assertNotIn("test-key", json.dumps(output) + err)

    def test_model_can_be_set_by_environment(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        os.environ["CHANNELWRIGHT_IMAGE_MODEL"] = "gpt-image-2.6-flare"
        prompt = self.tmp / "prompt.txt"
        prompt.write_text("anything")
        self.run_cli("image", "generate", "--prompt-file", prompt, "--out", self.tmp / "art")
        body = json.loads(self.state.calls("POST", "/openai/v1/images/generations")[0][4])
        self.assertEqual(body["model"], "gpt-image-2.6-flare")

    def test_missing_key_is_a_clear_message_not_a_crash(self):
        prompt = self.tmp / "prompt.txt"
        prompt.write_text("anything")
        code, _output, err = self.run_cli(
            "image", "generate", "--prompt-file", prompt, "--out", self.tmp / "art"
        )
        self.assertEqual(code, 5)
        self.assertIn("OPENAI_API_KEY", err)
        self.assertIn("never paste it into a chat", err)
        self.assertEqual(self.state.requests, [])


@unittest.skipIf(Image is None, "Pillow is not installed")
class FitAndPreview(CliTestCase):
    def test_fit_crops_to_16_by_9_under_the_limit(self):
        source = self.tmp / "source.png"
        Image.new("RGB", (1536, 1024), (200, 30, 120)).save(source)
        code, output, err = self.run_cli("image", "fit", source, self.tmp / "thumb.png")
        self.assertEqual(code, 0, err)
        self.assertTrue(output["under_2mb"])
        with Image.open(output["file"]) as fitted:
            self.assertEqual(fitted.size, (1280, 720))

    def test_noisy_image_falls_back_to_jpeg(self):
        source = self.tmp / "noise.png"
        Image.frombytes("RGB", (1600, 900), os.urandom(1600 * 900 * 3)).save(source)
        code, output, _err = self.run_cli("image", "fit", source, self.tmp / "thumb.png")
        self.assertEqual(code, 0)
        self.assertTrue(output["file"].endswith(".jpg"))
        self.assertTrue(output["under_2mb"])
        self.assertFalse((self.tmp / "thumb.png").exists())

    def test_tall_image_is_cropped_not_squashed(self):
        source = self.tmp / "tall.png"
        Image.new("RGB", (1000, 2000), (10, 10, 10)).save(source)
        code, output, _err = self.run_cli("image", "fit", source, self.tmp / "thumb.png")
        self.assertEqual(code, 0)
        with Image.open(output["file"]) as fitted:
            self.assertEqual(fitted.size, (1280, 720))

    def test_contact_sheet_shows_both_backgrounds(self):
        first, second = self.tmp / "a.png", self.tmp / "b.png"
        Image.new("RGB", (1280, 720), (255, 0, 255)).save(first)
        Image.new("RGB", (1280, 720), (0, 200, 255)).save(second)
        code, output, err = self.run_cli("image", "sheet", self.tmp / "sheet.png", first, second)
        self.assertEqual(code, 0, err)
        with Image.open(output["file"]) as sheet:
            self.assertEqual(sheet.size, (2 * (320 + 168 + 48), 2 * (180 + 32)))
            self.assertEqual(sheet.getpixel((2, 2)), (15, 15, 15))
            self.assertEqual(sheet.getpixel((sheet.width - 3, 2)), (255, 255, 255))


@unittest.skipIf(
    not any(shutil.which(name) for name in ("rsvg-convert", "inkscape", "magick")),
    "no SVG renderer installed",
)
class RenderSvg(CliTestCase):
    def test_svg_becomes_a_1280_by_720_png(self):
        source = self.tmp / "thumb.svg"
        source.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
            '<rect width="1280" height="720" fill="#0b0b12"/>'
            '<circle cx="640" cy="360" r="120" fill="#ff2bd6"/></svg>'
        )
        code, output, err = self.run_cli("image", "render-svg", source, self.tmp / "thumb.png")
        self.assertEqual(code, 0, err)
        self.assertEqual((output["width"], output["height"]), (1280, 720))
        if Image is not None:
            with Image.open(output["file"]) as rendered:
                self.assertEqual(rendered.size, (1280, 720))


if __name__ == "__main__":
    unittest.main()
