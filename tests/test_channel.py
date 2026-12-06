import unittest

from support import CliTestCase

from channelwright import youtube


class ChannelAndVideos(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_own_channel_summary(self):
        code, output, _err = self.run_cli("channel")
        self.assertEqual(code, 0)
        self.assertEqual(output["id"], "UC-mine")
        self.assertEqual(output["subscribers"], 1500)
        self.assertEqual(output["uploadsPlaylist"], "UU-uploads")
        self.assertFalse(output["hasBanner"])

    def test_public_channel_by_handle_adds_the_at_sign(self):
        code, output, _err = self.run_cli("channel", "--handle", "example")
        self.assertEqual(code, 0)
        self.assertEqual(output["title"], "Reference Channel")
        self.assertEqual(
            self.state.calls("GET", "/youtube/v3/channels")[0][2]["forHandle"], "@example"
        )

    def test_unknown_channel(self):
        code, _output, err = self.run_cli("channel", "--handle", "@nobody")
        self.assertEqual(code, 4)
        self.assertIn("No YouTube channel found", err)

    def test_listing_pages_through_the_uploads_playlist(self):
        code, output, _err = self.run_cli("videos", "list", "--max", "60")
        self.assertEqual(code, 0)
        self.assertEqual(len(output["videos"]), 60)
        self.assertEqual(output["videos"][0]["durationSeconds"], 3723)
        self.assertEqual(output["videos"][0]["views"], 1200)
        self.assertEqual(len(self.state.calls("GET", "/youtube/v3/playlistItems")), 2)
        self.assertEqual(len(self.state.calls("GET", "/youtube/v3/videos")), 2)  # batches of 50

    def test_transient_errors_are_retried(self):
        code, _output, _err = self.run_cli("channel", "--id", "flaky")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.state.calls("GET", "/youtube/v3/channels")), 3)

    def test_quota_error_comes_with_a_hint(self):
        self.state.quota_exhausted = True
        code, _output, err = self.run_cli("channel")
        self.assertEqual(code, 4)
        self.assertIn("quotaExceeded", err)
        self.assertIn("midnight Pacific", err)

    def test_duration_parser(self):
        self.assertEqual(youtube.duration_seconds("PT45S"), 45)
        self.assertEqual(youtube.duration_seconds("PT12M"), 720)
        self.assertEqual(youtube.duration_seconds("P1DT1S"), 86401)
        self.assertIsNone(youtube.duration_seconds("soon"))

    def test_tag_budget_counts_quotes_for_spaces(self):
        self.assertEqual(youtube.tags_length(["ai", "machine learning"]), 2 + 18 + 1)


class Playlists(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_list_create_add(self):
        code, output, _err = self.run_cli("playlists", "list")
        self.assertEqual(output[0]["id"], "PL1")
        code, output, _err = self.run_cli("playlists", "create", "--title", "New series")
        self.assertEqual(
            output, {"id": "PL-new", "title": "New series", "privacyStatus": "private"}
        )
        code, output, _err = self.run_cli("playlists", "add", "PL1", "v1")
        self.assertEqual(code, 0)
        self.assertEqual(output["playlistItemId"], "pli-1")


class Comments(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_channel_wide_listing(self):
        code, output, _err = self.run_cli("comments", "list")
        self.assertEqual(code, 0)
        self.assertEqual(output[0]["commentId"], "comment-1")
        self.assertEqual(output[0]["text"], "How does this scale?")
        query = self.state.calls("GET", "/youtube/v3/commentThreads")[0][2]
        self.assertEqual(query["allThreadsRelatedToChannelId"], "UC-mine")

    def test_reply_is_refused_without_confirmation(self):
        code, _output, err = self.run_cli("comments", "reply", "comment-1", "--text", "Thanks!")
        self.assertEqual(code, 2)
        self.assertIn("--confirm", err)
        self.assertEqual(self.state.calls("POST", "/youtube/v3/comments"), [])

    def test_confirmed_reply_is_posted(self):
        code, output, _err = self.run_cli(
            "comments", "reply", "comment-1", "--text", "Thanks!", "--confirm"
        )
        self.assertEqual(code, 0)
        self.assertTrue(output["posted"])

    def test_empty_reply_is_refused(self):
        code, _output, err = self.run_cli(
            "comments", "reply", "comment-1", "--text", "  ", "--confirm"
        )
        self.assertEqual(code, 2)
        self.assertIn("empty", err)


class Analytics(CliTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def test_channel_preset_maps_columns_to_rows(self):
        code, output, _err = self.run_cli("analytics", "--days", "28")
        self.assertEqual(code, 0)
        self.assertEqual(output["rows"][0]["views"], 1)
        self.assertIn("averageViewPercentage", output["columns"])
        query = self.state.calls("GET", "/analytics/v2/reports")[0][2]
        self.assertEqual(query["ids"], "channel==MINE")

    def test_top_videos_preset(self):
        code, output, _err = self.run_cli(
            "analytics", "videos", "--start", "2026-01-01", "--end", "2026-01-28"
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            output["rows"], [{"video": "v1", "views": 900}, {"video": "v2", "views": 300}]
        )
        query = self.state.calls("GET", "/analytics/v2/reports")[0][2]
        self.assertEqual(query["sort"], "-views")
        self.assertEqual(query["startDate"], "2026-01-01")

    def test_retention_needs_a_video(self):
        code, _output, err = self.run_cli("analytics", "retention")
        self.assertEqual(code, 2)
        self.assertIn("--video", err)

    def test_custom_report(self):
        code, _output, _err = self.run_cli(
            "analytics", "--metrics", "views,likes", "--dimensions", "country"
        )
        self.assertEqual(code, 0)
        query = self.state.calls("GET", "/analytics/v2/reports")[0][2]
        self.assertEqual(query["metrics"], "views,likes")
        self.assertEqual(query["dimensions"], "country")


if __name__ == "__main__":
    unittest.main()
