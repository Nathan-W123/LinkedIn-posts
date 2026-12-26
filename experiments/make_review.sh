#!/usr/bin/env bash
# One text file with all source, for reviewers who cannot open the repo -> build/review/source.txt
cd "$(dirname "$0")/.."; mkdir -p build/review
for f in .gitignore requirements.txt context.md INTERFACE.md Makefile .claude/*.md .claude/goatedbackendloop/*.md results/flow_*.csv src/*.cpp src/*.hpp */context*.md */*/context*.md data/*.cfg data/*.csv data/SOURCES.md experiments/*.py experiments/*.sh tests/*.py results/validation.json results/flow_check.json post/caption.md post/instagram_caption.md post/first_comment.md post/numbers.md video/*.py video/*.json video/audio/beats.json; do echo "===== $f ====="; cat "$f"; echo; done > build/review/source.txt
