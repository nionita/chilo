set -eu
p=../fp1-250-sprt-20261219
s=../g4-1450-900-12/source
sed -e '/bool allowFutility =/i\    bool spareQuiet = depth == protectedDepth;' -e 's/futilityMargins\[depth\] <= alpha) {/futilityMargins[depth] <= alpha \&\& !std::exchange(spareQuiet, false)) {/' "$s/search.cpp" > search.inc
{ echo '#include <utility>'; echo 'static int protectedDepth;'; echo '#include "search.inc"'; sed '/SearchLimits limits/i\    protectedDepth = std::stoi(argv[8]);' probe.cpp; } > variant.cpp
g++ -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2 $(cat "$p/flags1.txt") -I"$s" variant.cpp $(find "$p"/obj1/release-avx2 -name '*.o' ! -name 'search*') -o probe
