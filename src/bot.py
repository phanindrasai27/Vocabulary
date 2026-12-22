import argparse
import logging
import sys
from dotenv import load_dotenv
from content_manager import ContentManager, HistoryError
from reply_engine import ReplyEngine
from x_client import XClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def post_word(cm, client, dry_run):
    """Records the word before posting, and restores the record if the post fails.

    A word is written to the history first so a crash cannot leave a posted word
    unrecorded. It is removed again only if this run added it and X definitively
    rejected the post. When the outcome is unknown, such as a timeout, the tweet may
    exist, so the word stays recorded and the run fails.
    """
    word_data = cm.get_next_word()
    if not word_data:
        logger.error("Failed to generate word data. Check Groq API key and logs.")
        return 1

    post_content = cm.generate_post_text(word_data)

    if dry_run:
        logger.info(f"[DRY RUN] Content to post:\n{post_content}")
        return 0

    try:
        added = cm.mark_as_used(word_data['word'])
    except HistoryError as exc:
        logger.error("Not posting: %s", exc)
        return 1

    outcome = client.post_tweet(post_content)

    if outcome == "posted":
        logger.info(f"Posted and marked '{word_data['word']}' as used.")
        return 0

    if outcome == "unknown":
        logger.error(
            "The post may have reached X, so '%s' stays recorded and will not be posted again.",
            word_data['word'],
        )
        return 1

    logger.error("Failed to post tweet.")
    if not added:
        logger.error("This word was already recorded, so the history is left as it was.")
        return 1
    try:
        cm.unmark(word_data['word'])
    except HistoryError as exc:
        logger.error("Posted nothing, but could not restore the history: %s", exc)
    return 1


def main():
    parser = argparse.ArgumentParser(description="X Vocabulary Bot")
    parser.add_argument("--mode", choices=["post", "reply"], required=True, help="Mode of operation: 'post' for scheduled words, 'reply' for contextual replies")
    parser.add_argument("--text", help="Text to analyze for reply mode (simulating a tweet)")
    parser.add_argument("--dry-run", action="store_true", help="Run without actually posting to X")

    args = parser.parse_args()

    # Load env vars
    load_dotenv()

    try:
        cm = ContentManager()
    except HistoryError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    reply_engine = ReplyEngine()

    if args.mode == "post":
        logger.info("Starting Curated Word Post job...")
        sys.exit(post_word(cm, XClient(), args.dry_run))

    logger.info("Starting Contextual Reply job...")
    if not args.text:
        logger.error("Reply mode requires --text argument to analyze.")
        sys.exit(1)

    analysis = reply_engine.analyze_text(args.text)
    if not analysis:
        logger.info("No trigger words found in the text.")
        return

    found_word, suggestion = analysis
    reply_content = reply_engine.generate_reply(found_word, suggestion)
    if args.dry_run:
        logger.info(f"[DRY RUN] Would reply: '{reply_content}'")
        return
    logger.info(f"Generated reply: {reply_content}")


if __name__ == "__main__":
    main()
