# story/

What: the story and words of the car engine Reel. It shows the logic of the machine, not its history.

- script.md: final narration and what is on screen. The "Say" column is the source of truth for the voice.
- chain.md: problem, failure, fix, part, and the facts to confirm.
- shots.md: shot list with estimated times and notes for graphics.
- hooks_brief.md: what the first line must set up.
- drafts.md: the two drafts and why they were merged this way.

Depends on it: audio/ (story.json copies the "Say" lines), video/ (shots), post/ (sources and caption). If a line changes, rerun the sound first, because beats.json sets the timing.
