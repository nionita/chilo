#include "match_statistics.h"
#include <algorithm>
#include <cmath>
#include <iostream>
int main() {
    matchplay::SprtSettings settings{0,5,.05,.05};
    double maximum=0; unsigned count=0;
    for(unsigned a=0;a<=5;++a) for(unsigned b=0;b+a<=5;++b)
    for(unsigned c=0;c+b+a<=5;++c) for(unsigned d=0;d+c+b+a<=5;++d)
    for(unsigned e=0;e+d+c+b+a<=5;++e) {
        matchplay::PairStats s; s.bins={a,b,c,d,e};
        maximum=std::max(maximum,std::abs(matchplay::normalizedLLR(s,settings)));++count;
    }
    const double boundary=std::log(19.0);
    std::cout<<"states="<<count<<" maximum_absolute_llr="<<maximum<<" boundary="<<boundary<<'\n';
    return maximum<boundary?0:1;
}
