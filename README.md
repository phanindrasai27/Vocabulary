# Vocabulary

A Python project for people who want to run or study a vocabulary bot on X. The job is designed to ask Groq for a word and post it to the configured X account. The posting workflow is currently disabled. GitHub disables scheduled workflows after a period without repository activity. A separate local example suggests simpler wording; it does not reply on X.

## Set up a local copy

Use Python 3.10. From a clone:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

Run the local wording example with `.venv/bin/python src/reply_engine.py`. It prints one suggested replacement without contacting Groq or X. Run the test suite with `.venv/bin/python -m unittest discover -s tests -v`. Tests use mocks for external services and need no credentials.

## Where the bot runs

- [`src/bot.py`](src/bot.py) contains the CLI for vocabulary generation and the local reply prototype.
- [`src/reply_engine.py`](src/reply_engine.py) checks words against a local list of alternatives.
- [`data/`](data/) contains the bot's word history and vocabulary data.
- [The posting workflow](.github/workflows/daily_post.yml) is separate from CI. Its `30 * * * *` cron is configured to run hourly at minute 30 UTC when enabled. It is currently paused. An enabled successful job can post to the configured account and commit the word history.

A word is written to the history before it is posted, and removed again only if this run added it and X definitively rejected the post. When the outcome is unknown, such as a timeout, the word stays recorded and the run fails, because the tweet may already exist. A throttled request (HTTP 429) is treated as unknown too, so that hour skips a word rather than risking a second post. The record is durable once the workflow commits it: the history commit runs even when the job fails after posting. If the history cannot be read or written, the job exits with an error instead of starting a new history.

The `--dry-run` flag prevents posting but the vocabulary generation path still calls Groq. It is not the offline example above. Do not use real credentials to test a pull request.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the review process and [CHANGELOG.md](CHANGELOG.md) for unreleased changes.
