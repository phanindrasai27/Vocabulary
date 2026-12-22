# Changelog

## Unreleased

- Document setup, the offline wording example and the scheduled posting workflow.
- Run mocked posting and wording tests in pull-request CI.
- Report failed posts, missing credentials and client setup failures as command failures. Only the explicit dry run simulates a post. The posting workflow remains paused.
- Record a word before posting it and restore the record if the post fails, so a rejected post cannot look successful or be posted twice.
- Refuse to run when the word history cannot be read or written instead of starting a new history.
- Leave an already-recorded word in place when a post is rejected, instead of deleting the earlier record.
- Run one posting job at a time, and commit the word history even when the run fails after posting.
- Pin the posting workflow's actions to commit SHAs, since that job has write permission.
