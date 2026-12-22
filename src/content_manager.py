import logging
import os
import json
from groq_provider import GroqProvider

logger = logging.getLogger(__name__)


class HistoryError(RuntimeError):
    """The word history could not be read or written, so posting must not continue."""


class ContentManager:
    def __init__(self, history_path="data/history.json"):
        self.groq_provider = GroqProvider()
        self.history_path = history_path
        self.history = self.load_history()

    def load_history(self):
        """Loads the history of used words, refusing to guess when the file is unreadable."""
        if not os.path.exists(self.history_path):
            return []

        try:
            with open(self.history_path, 'r', encoding='utf-8') as f:
                history = json.load(f)
        except (OSError, ValueError) as exc:
            raise HistoryError(
                f"Cannot read {self.history_path}: {exc}. Refusing to run, because starting "
                "over would drop the record of words already posted."
            ) from exc

        if not isinstance(history, list) or not all(isinstance(word, str) for word in history):
            raise HistoryError(
                f"{self.history_path} is not a list of words. Refusing to run rather than "
                "replace it with a new one."
            )
        return history

    def save_history(self):
        """Writes the history atomically, raising instead of logging and continuing."""
        temporary = f"{self.history_path}.tmp"
        try:
            with open(temporary, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, self.history_path)
        except OSError as exc:
            raise HistoryError(f"Cannot write {self.history_path}: {exc}") from exc

    def get_next_word(self):
        """Generates a word using Groq, avoiding history."""
        word_data = self.groq_provider.generate_word(self.history)
        if word_data:
            return word_data

        logger.error("Groq failed to generate a word.")
        return None

    def mark_as_used(self, word_text):
        """Records a word as used and saves immediately.

        Returns True only when this call added the word, so a failed post can put the
        history back exactly as it was without deleting an earlier legitimate record.
        """
        added = word_text not in self.history
        if added:
            self.history.append(word_text)
            self.save_history()
        return added

    def unmark(self, word_text):
        """Removes a word recorded before a post that did not go out."""
        if word_text in self.history:
            self.history.remove(word_text)
        self.save_history()

    def generate_post_text(self, word_data):
        """Formats the tweet content."""
        return (
            f"{word_data['word'].upper()}\n\n"
            f"ℹ️ {word_data['meaning']}\n\n"
            f"🗣️ “{word_data['sentence']}”\n\n"
            f"🏷️ {word_data['domain']}"
        )


if __name__ == "__main__":
    # Test
    logging.basicConfig(level=logging.INFO)
    cm = ContentManager()
    print("Generating word with Groq...")
    word = cm.get_next_word()
    if word:
        print(cm.generate_post_text(word))
    else:
        print("Failed to generate word.")
