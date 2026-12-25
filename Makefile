CXX ?= g++
CXXFLAGS ?= -std=c++17 -O3 -march=native -ffast-math -fopenmp -mprefer-vector-width=512 -Wall
OBJ = $(patsubst src/%.cpp,build/%.o,$(wildcard src/*.cpp))
build/moonsim: $(OBJ)
	$(CXX) $(CXXFLAGS) $^ -o $@
build/%.o: src/%.cpp $(wildcard src/*.hpp)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -c $< -o $@
clean:
	rm -rf build
.PHONY: clean
