set -eu
p=../fp1-250-sprt-20261219
g++ -static -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2 $(cat "$p/flags1.txt") -I../g4-1450-900-12/source probe.cpp "$p"/obj1/release-avx2/*.o -o probe
