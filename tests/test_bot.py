import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import bot
from content_manager import ContentManager, HistoryError
from reply_engine import ReplyEngine
import x_client


class BotTests(unittest.TestCase):
    def test_failed_post_returns_failure_and_restores_history(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(bot, "XClient") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            service.return_value.post_tweet.return_value = "rejected"
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            manager.return_value.mark_as_used.assert_called_once_with("test")
            manager.return_value.unmark.assert_called_once_with("test")

    def test_an_unknown_outcome_keeps_the_record_and_fails(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(bot, "XClient") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            service.return_value.post_tweet.return_value = "unknown"
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            manager.return_value.unmark.assert_not_called()

    def test_the_real_wrapper_reports_three_outcomes(self):
        keys = dict.fromkeys(
            ("CONSUMER_KEY", "CONSUMER_SECRET", "ACCESS_TOKEN", "ACCESS_TOKEN_SECRET"),
            "offline-test-value",
        )
        with patch.dict(os.environ, keys, clear=True), \
             patch.object(x_client.tweepy, "Client") as client:
            wrapper = x_client.XClient()
            client.return_value.create_tweet.return_value.data = {"id": "1"}
            self.assertEqual(wrapper.post_tweet("text"), "posted")
            client.return_value.create_tweet.side_effect = TimeoutError("timed out")
            self.assertEqual(wrapper.post_tweet("text"), "unknown")
            response = type(
                "Response", (),
                {"status": 403, "reason": "Forbidden", "text": "no", "json": lambda self: {}},
            )()
            client.return_value.create_tweet.side_effect = x_client.tweepy.Forbidden(response)
            self.assertEqual(wrapper.post_tweet("text"), "rejected")

    def test_dry_run_never_posts_or_records(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post", "--dry-run"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(bot, "XClient") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 0)
            service.return_value.post_tweet.assert_not_called()
            manager.return_value.mark_as_used.assert_not_called()

    def test_real_wrapper_with_missing_credentials_fails_without_recording(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(x_client.tweepy, "Client") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            service.assert_not_called()
            manager.return_value.unmark.assert_called_once_with("test")

    def test_real_wrapper_with_client_setup_failure_does_not_record_a_post(self):
        keys = dict.fromkeys(
            ("CONSUMER_KEY", "CONSUMER_SECRET", "ACCESS_TOKEN", "ACCESS_TOKEN_SECRET"),
            "offline-test-value",
        )
        with patch.dict(os.environ, keys, clear=True), \
             patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(x_client.tweepy, "Client", side_effect=RuntimeError("test setup failed")):
            manager.return_value.get_next_word.return_value = {"word": "test"}
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            manager.return_value.unmark.assert_called_once_with("test")

    def test_wording_example_matches_a_whole_word(self):
        engine = ReplyEngine()
        self.assertEqual(engine.analyze_text("Please UTILIZE this."), ("utilize", "use"))
        self.assertIsNone(engine.analyze_text("It's underutilized."))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "history.json"
        self.addCleanup(self.folder.cleanup)

    def manager(self):
        with patch("content_manager.GroqProvider"):
            return ContentManager(history_path=str(self.path))

    def test_unparseable_history_refuses_to_run_instead_of_starting_over(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(HistoryError):
            self.manager()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")

    def test_history_of_the_wrong_shape_refuses_to_run(self):
        self.path.write_text(json.dumps({"words": ["a"]}), encoding="utf-8")
        with self.assertRaises(HistoryError):
            self.manager()

    def test_a_word_is_recorded_before_the_post_and_restored_when_it_fails(self):
        self.path.write_text(json.dumps(["kept"]), encoding="utf-8")
        cm = self.manager()
        cm.mark_as_used("next")
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), ["kept", "next"])
        cm.unmark("next")
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), ["kept"])

    def test_a_history_that_cannot_be_written_stops_the_post(self):
        self.path.write_text(json.dumps(["kept"]), encoding="utf-8")
        cm = self.manager()
        with patch("content_manager.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(HistoryError):
                cm.mark_as_used("next")
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), ["kept"])

    def test_a_word_that_was_already_recorded_survives_a_failed_post(self):
        existing = [f"word-{index}" for index in range(313)]
        self.path.write_text(json.dumps(existing), encoding="utf-8")
        before = self.path.read_bytes()
        cm = self.manager()
        self.assertFalse(cm.mark_as_used("word-7"))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(cm.history), 313)

    def test_the_command_fails_before_posting_when_the_history_is_unreadable(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager", side_effect=HistoryError("unreadable")), \
             patch.object(bot, "XClient") as service:
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            service.assert_not_called()
