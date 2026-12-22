import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import bot
from reply_engine import ReplyEngine


class BotTests(unittest.TestCase):
    def test_failed_post_returns_failure_and_leaves_history_unchanged(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(bot, "XClient") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            service.return_value.post_tweet.return_value = False
            with self.assertRaises(SystemExit) as err:
                bot.main()
            self.assertEqual(err.exception.code, 1)
            manager.return_value.mark_as_used.assert_not_called()

    def test_dry_run_never_posts_or_updates_history(self):
        with patch.object(sys, "argv", ["bot.py", "--mode", "post", "--dry-run"]), \
             patch.object(bot, "load_dotenv"), \
             patch.object(bot, "ContentManager") as manager, \
             patch.object(bot, "XClient") as service:
            manager.return_value.get_next_word.return_value = {"word": "test"}
            bot.main()
            service.return_value.post_tweet.assert_not_called()
            manager.return_value.mark_as_used.assert_not_called()

    def test_wording_example_matches_a_whole_word(self):
        engine = ReplyEngine()
        self.assertEqual(engine.analyze_text("Please UTILIZE this."), ("utilize", "use"))
        self.assertIsNone(engine.analyze_text("It's underutilized."))
