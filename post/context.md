# post/
The text for the LinkedIn post. The video itself is delivered separately.

- `caption.md`: the post. Under 1,500 characters.
- `instagram_caption.md`: the caption for the Reel.
- `first_comment.md`: the first comment. Replace [REPO LINK] before posting.
- `numbers.md`: every number in the caption, with its value and source.

**In:** `results/summary.json`, `results/clumps.txt`, `results/story_checks.txt`, `data/sources.md`. **Out:** nothing; nothing in the code reads these files.
**Update by hand** after a new run, since no script writes them.

Gotchas
- Hours in `results/` count from the start of the run. The caption counts from contact, one hour later.
- Keep "debris, not a finished Moon" in the caption.
