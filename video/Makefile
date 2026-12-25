CXX ?= g++
libsplat.so: splat.cpp
	$(CXX) -std=c++17 -O3 -march=native -ffast-math -fopenmp -shared -fPIC -Wall $< -o $@
clean:
	rm -f libsplat.so
.PHONY: clean
