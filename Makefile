CXXFLAGS ?= -O3 -march=native -std=c++17 -Wall -Wextra
BIN := build/lapopt

core: $(BIN)

$(BIN): src/main.cpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -o $@ src/main.cpp

lap: core
	python3 experiments/run_all.py

test: core
	python3 tests/run_tests.py

track:
	python3 data/build_track.py

video/build/render: video/render.cpp
	mkdir -p video/build
	$(CXX) -O3 -march=native -ffast-math -std=c++17 -pthread -o $@ $<

frames: video/build/render
	python3 video/scene.py
	python3 video/shots.py

video: frames
	sh video/render.sh 1080 video/build/chunks
	for f in video/build/chunks/*.mkv; do echo "file 'chunks/$$(basename $$f)'"; done > video/build/list.txt
	ffmpeg -y -loglevel error -f concat -i video/build/list.txt -c copy video/build/silent.mkv
	python3 video/add_text.py burn video/build/silent.mkv monaco_lap_optimizer.mp4

reel: video/build/render
	python3 video/scene.py
	python3 video/reel.py
	sh video/render.sh 1080 video/build/reel 0 1812 video/build/reel_frames.bin
	for f in video/build/reel/*.mkv; do echo "file 'reel/$$(basename $$f)'"; done > video/build/reel_list.txt
	ffmpeg -y -loglevel error -f concat -i video/build/reel_list.txt -c copy video/build/reel_silent.mkv
	python3 video/reel_text.py video/build/reel_silent.mkv monaco_reel_9x16.mp4 monaco_reel_4x5.mp4

all: track core lap test video

.PHONY: core lap test track frames video reel all
