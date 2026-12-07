import json
import os
import unittest
from datetime import UTC, datetime, timedelta

from support import TINY_PNG, CliTestCase

from channelwright import transport, youtube


def future(hours: int = 48) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S+00:00")


class SafetyGates(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()
        self.video = self.tmp / "video.mp4"
        self.video.write_bytes(os.urandom(4096))

    def _no_upload_started(self):
        self.assertEqual(self.state.calls("POST", "/upload/"), [])

    def test_audience_and_ai_disclosure_must_be_explicit(self):
        meta = self.meta(madeForKids=None, containsSyntheticMedia=None)
        code, _output, err = self.run_cli("upload", self.video, "--meta", meta)
        self.assertEqual(code, 2)
        self.assertIn("madeForKids must be set explicitly", err)
        self.assertIn("containsSyntheticMedia must be set explicitly", err)
        self._no_upload_started()

    def test_public_needs_the_approval_flag(self):
        code, _output, err = self.run_cli(
            "upload", self.video, "--meta", self.meta(privacyStatus="public")
        )
        self.assertEqual(code, 2)
        self.assertIn("--allow-public", err)
        self._no_upload_started()

    def test_scheduling_needs_the_approval_flag(self):
        code, _output, err = self.run_cli(
            "upload", self.video, "--meta", self.meta(publishAt=future())
        )
        self.assertEqual(code, 2)
        self.assertIn("--allow-public", err)
        self._no_upload_started()

    def test_schedule_in_the_past_is_refused(self):
        meta = self.meta(publishAt="2020-01-01T00:00:00Z")
        code, _output, err = self.run_cli("upload", self.video, "--meta", meta, "--allow-public")
        self.assertEqual(code, 2)
        self.assertIn("future", err)

    def test_unknown_keys_and_limits_are_reported_together(self):
        meta = self.meta(title="x" * 101, privacy="public", tags=["a" * 300, "b" * 300])
        code, _output, err = self.run_cli("upload", self.video, "--meta", meta)
        self.assertEqual(code, 2)
        self.assertIn("unknown keys: privacy", err)
        self.assertIn("YouTube allows 100", err)
        self.assertIn("YouTube allows 500", err)

    def test_dry_run_sends_nothing(self):
        code, output, _err = self.run_cli("upload", self.video, "--meta", self.meta(), "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(output["dry_run"])
        self.assertEqual(output["plan"]["resource"]["status"]["privacyStatus"], "private")
        self.assertIs(output["plan"]["resource"]["status"]["selfDeclaredMadeForKids"], False)
        self.assertEqual(self.state.requests, [])

    def test_oversized_thumbnail_is_refused_before_upload(self):
        big = self.tmp / "big.png"
        big.write_bytes(b"0" * (2 * 1024 * 1024 + 1))
        code, _output, err = self.run_cli(
            "upload", self.video, "--meta", self.meta(), "--thumbnail", big
        )
        self.assertEqual(code, 2)
        self.assertIn("2 MB", err)
        self._no_upload_started()


class ResumableUpload(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()
        self.payload = os.urandom(700 * 1024 + 123)
        self.video = self.tmp / "video.mp4"
        self.video.write_bytes(self.payload)
        self.meta_dict = youtube.validate_meta(
            json.loads(self.meta().read_text()), require_declarations=True
        )

    def test_chunks_arrive_intact(self):
        seen = []
        created = youtube.upload_video(
            self.video,
            self.meta_dict,
            chunk_size=256 * 1024,
            progress=lambda sent, total: seen.append(sent),
        )
        self.assertEqual(created["id"], "vid-123")
        self.assertEqual(bytes(self.state.upload_bytes), self.payload)
        self.assertEqual(seen[-1], len(self.payload))
        self.assertEqual(self.state.upload_total, len(self.payload))
        self.assertEqual(self.state.upload_meta["snippet"]["title"], "How retrieval really works")
        self.assertEqual(self.state.upload_meta["status"]["containsSyntheticMedia"], True)

    def test_resumes_after_a_partial_chunk_and_server_error(self):
        self.state.upload_fail_once = True
        created = youtube.upload_video(self.video, self.meta_dict, chunk_size=256 * 1024)
        self.assertEqual(created["id"], "vid-123")
        self.assertEqual(bytes(self.state.upload_bytes), self.payload)
        probes = [
            entry
            for entry in self.state.calls("PUT", "/upload/session/1")
            if entry[3].get("Content-Range", "").startswith("bytes */")
        ]
        self.assertEqual(len(probes), 1)

    def test_refuses_a_session_on_another_host(self):
        self.state.upload_location_override = "http://203.0.113.9/upload/session/1"
        with self.assertRaises(transport.ApiError):
            youtube.upload_video(self.video, self.meta_dict, chunk_size=256 * 1024)
        self.assertEqual(self.state.calls("PUT", "/upload/session/1"), [])

    def test_chunk_size_must_be_a_multiple_of_256k(self):
        with self.assertRaises(youtube.ValidationError):
            youtube.upload_video(self.video, self.meta_dict, chunk_size=1000)


class UploadCommand(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()
        self.video = self.tmp / "video.mp4"
        self.video.write_bytes(os.urandom(50_000))
        self.thumb = self.tmp / "thumb.png"
        self.thumb.write_bytes(TINY_PNG)
        self.captions = self.tmp / "captions.srt"
        self.captions.write_text("1\n00:00:00,000 --> 00:00:02,000\nHello\n")

    def test_upload_then_thumbnail_captions_and_playlist(self):
        code, output, err = self.run_cli(
            "upload",
            self.video,
            "--meta",
            self.meta(),
            "--thumbnail",
            self.thumb,
            "--captions",
            self.captions,
            "--captions-language",
            "en",
            "--playlist",
            "PL1",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(output["videoId"], "vid-123")
        self.assertEqual(output["privacyStatus"], "private")
        self.assertEqual(
            [step["step"] for step in output["followups"]], ["thumbnail", "captions", "playlist"]
        )
        self.assertTrue(all(step["ok"] for step in output["followups"]))
        self.assertIn("uploaded 100%", err)

        thumbnail_call = self.state.calls("POST", "/upload/youtube/v3/thumbnails/set")[0]
        self.assertEqual(thumbnail_call[2]["videoId"], "vid-123")
        self.assertEqual(thumbnail_call[3]["Content-Type"], "image/png")
        self.assertEqual(thumbnail_call[4], TINY_PNG)

        captions_call = self.state.calls("POST", "/upload/youtube/v3/captions")[0]
        self.assertIn("multipart/related", captions_call[3]["Content-Type"])
        self.assertIn(b'"language": "en"', captions_call[4])
        self.assertIn(b"Hello", captions_call[4])

        playlist_call = self.state.calls("POST", "/youtube/v3/playlistItems")[0]
        body = json.loads(playlist_call[4])
        self.assertEqual(body["snippet"]["resourceId"]["videoId"], "vid-123")

    def test_followup_failure_keeps_the_video_id_and_explains(self):
        self.state.thumbnail_status = 403
        code, output, _err = self.run_cli(
            "upload", self.video, "--meta", self.meta(), "--thumbnail", self.thumb
        )
        self.assertEqual(code, 7)
        self.assertEqual(output["videoId"], "vid-123")
        step = output["followups"][0]
        self.assertFalse(step["ok"])
        self.assertIn("phone-verified", step["hint"])

    def test_public_upload_goes_through_once_approved(self):
        code, output, _err = self.run_cli(
            "upload", self.video, "--meta", self.meta(privacyStatus="public"), "--allow-public"
        )
        self.assertEqual(code, 0)
        self.assertEqual(output["privacyStatus"], "public")

    def test_upload_kept_private_by_youtube_is_reported(self):
        self.state.privacy_lock = True
        code, output, err = self.run_cli(
            "upload", self.video, "--meta", self.meta(privacyStatus="public"), "--allow-public"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(output["privacyStatus"], "private")
        self.assertEqual(output["privacyHeld"], {"requested": "public", "kept": "private"})
        self.assertIn("yt_api_form", output["hint"])

    def test_private_upload_is_not_flagged(self):
        self.state.privacy_lock = True
        code, output, err = self.run_cli("upload", self.video, "--meta", self.meta())
        self.assertEqual(code, 0, err)
        self.assertNotIn("privacyHeld", output)

    def test_captions_need_a_language(self):
        code, _output, err = self.run_cli(
            "upload", self.video, "--meta", self.meta(), "--captions", self.captions
        )
        self.assertEqual(code, 2)
        self.assertIn("--captions-language", err)


class UpdateCommand(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_title_change_keeps_the_rest_of_the_snippet(self):
        changes = self.write_json("changes.json", {"title": "A sharper title"})
        code, output, err = self.run_cli("update", "v1", "--meta", changes)
        self.assertEqual(code, 0, err)
        sent = self.state.puts[0]
        self.assertEqual(sent["snippet"]["title"], "A sharper title")
        self.assertEqual(sent["snippet"]["description"], "Existing description")
        self.assertEqual(sent["snippet"]["categoryId"], "28")
        self.assertNotIn("status", sent)
        self.assertEqual(self.state.calls("PUT", "/youtube/v3/videos")[0][2]["part"], "snippet")
        self.assertEqual(output["id"], "v1")

    def test_going_public_needs_the_flag_then_works(self):
        changes = self.write_json("changes.json", {"privacyStatus": "public"})
        code, _output, err = self.run_cli("update", "v1", "--meta", changes)
        self.assertEqual(code, 2)
        self.assertIn("--allow-public", err)
        self.assertEqual(self.state.puts, [])

        code, output, _err = self.run_cli("update", "v1", "--meta", changes, "--allow-public")
        self.assertEqual(code, 0)
        self.assertEqual(self.state.puts[0]["status"]["privacyStatus"], "public")
        self.assertNotIn("snippet", self.state.puts[0])
        self.assertEqual(output["privacyStatus"], "public")
        self.assertNotIn("privacyHeld", output)

    def test_release_kept_private_by_youtube_is_reported(self):
        self.state.privacy_lock = True
        changes = self.write_json("changes.json", {"privacyStatus": "public"})
        code, output, err = self.run_cli("update", "v1", "--meta", changes, "--allow-public")
        self.assertEqual(code, 0, err)
        self.assertEqual(output["privacyHeld"], {"requested": "public", "kept": "private"})
        self.assertIn("audit", output["hint"])

    def test_schedule_kept_private_by_youtube_is_reported(self):
        self.state.privacy_lock = True
        changes = self.write_json(
            "changes.json", {"privacyStatus": "private", "publishAt": future()}
        )
        code, output, err = self.run_cli("update", "v1", "--meta", changes, "--allow-public")
        self.assertEqual(code, 0, err)
        self.assertEqual(output["privacyHeld"]["requested"], "scheduled")

    def test_schedule_that_takes_is_not_flagged(self):
        changes = self.write_json(
            "changes.json", {"privacyStatus": "private", "publishAt": future()}
        )
        code, output, err = self.run_cli("update", "v1", "--meta", changes, "--allow-public")
        self.assertEqual(code, 0, err)
        self.assertTrue(output["publishAt"])
        self.assertNotIn("privacyHeld", output)

    def test_refused_release_points_at_the_audit(self):
        self.state.privacy_refuse = True
        changes = self.write_json("changes.json", {"privacyStatus": "unlisted"})
        code, _output, err = self.run_cli("update", "v1", "--meta", changes)
        self.assertEqual(code, 4)
        self.assertIn("privacyLocked", err)
        self.assertIn("yt_api_form", err)

    def test_refused_title_change_is_not_blamed_on_the_audit(self):
        self.state.privacy_refuse = True
        changes = self.write_json("changes.json", {"title": "New", "privacyStatus": "private"})
        code, _output, err = self.run_cli("update", "v1", "--meta", changes)
        self.assertEqual(code, 0, err)

    def test_update_does_not_demand_declarations(self):
        changes = self.write_json("changes.json", {"tags": ["new"]})
        code, _output, _err = self.run_cli("update", "v1", "--meta", changes, "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(self.state.requests, [])


if __name__ == "__main__":
    unittest.main()
