#include "match_statistics.h"
#include <iostream>

int main() {
    matchplay::PairStats counts;
    int a, b;
    while (std::cin >> a >> b) {
        if (a < 0 || a > 2 || b < 0 || b > 2) return 1;
        counts.addPair(a,b);
        std::cout << matchplay::statistics(counts,{0,5,.05,.05}).dump() << std::endl;
    }
    return 0;
}
