CXXFLAGS := -std=c++17 -O3 -march=native -Wall -Wextra
CORE := src/main.cpp src/derivatives.cpp src/section.cpp src/span.cpp src/vortex.cpp
build/tacoma: $(CORE) $(wildcard src/*.hpp)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) $(CORE) -o $@
build/flow2d: src/flow2d.cpp
	@mkdir -p build/flow
	$(CXX) $(CXXFLAGS) -fopenmp -fno-math-errno -fno-trapping-math $< -o $@
.PHONY: all
all: build/tacoma
	python3 experiments/validate.py
	bash experiments/render_all.sh
	python3 video/add_text.py
