# make            build the ray tracer
# make test       targeted physics checks
# make video      ray maps, frames, text, final MP4
CXXFLAGS = -O3 -march=native -ffast-math -fno-finite-math-only -fopenmp -fPIC -std=c++17 -Wall
build/libkerr.so: src/geodesic.cpp src/raymap.cpp src/geodesic.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -shared -o $@ src/geodesic.cpp src/raymap.cpp
.PHONY: test video all clean
all: build/libkerr.so test video
test: build/libkerr.so
	python3 -m pytest -q tests
video: build/libkerr.so
	python3 video/render.py
clean:
	rm -rf build video/work
