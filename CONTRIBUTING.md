# Contributing

Fork the repo if you do not have write access. Use a short branch from `main` and a commit subject saying what changed. See [the local setup](README.md#set-up-a-local-copy).

Run these before opening a pull request:

```sh
.venv/bin/python src/reply_engine.py
.venv/bin/python -m unittest discover -s tests -v
```

New behavior goes in `src/`; tests go in `tests/`. Add a failing regression test for a bug fix and stub external calls instead of using X or Groq credentials. Do not commit `.env` files or post from an account to verify a PR. Keep automated word-history updates out of unrelated changes.

The maintainer checks the diff, the offline test output, and whether the posting job's behavior changes. Wait for `offline-tests` before merging. There is no published review turnaround.

The posting job and the word history are coupled: it posts first, then pushes the history update. Before requiring all changes to arrive through pull requests, move history outside the protected code branch to durable storage or a dedicated state branch. Keep one writer, update state after confirmed delivery, and handle retries without posting twice. This patch leaves the workflow paused and does not change branch rules.
