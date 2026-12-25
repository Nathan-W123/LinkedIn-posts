# make            build the ray tracer
# make test       targeted physics checks
# make video      the 24 s short cut
# make reel       the 60 s Reel and its 4:5 crop
CXXFLAGS = -O3 -march=native -ffast-math -fno-finite-math-only -mprefer-vector-width=512 -fopenmp -fPIC -std=c++17 -Wall
build/libkerr.so: src/geodesic.cpp src/raymap.cpp src/geodesic.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -shared -o $@ src/geodesic.cpp src/raymap.cpp
.PHONY: test video reel all clean
all: build/libkerr.so test video reel
test: build/libkerr.so
	python3 -m pytest -q tests
video: build/libkerr.so
	python3 video/render.py
reel: build/libkerr.so
	python3 video/reel.py
	python3 video/reel.py --finish
clean:
	rm -rf build video/work
