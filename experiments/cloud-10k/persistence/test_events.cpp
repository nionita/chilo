#include "persistence.h"
#include <cassert>
int main() {
    using namespace persist;
    Parent a{5,0,3}, b{5,1,3}, c{5,0,4};
    iteration=5;
    auto g=visit(a);
    cut(g,a,1,2);
    cut(g,a,2,2);
    cut(g,a,3,2);
    commit();
    iteration=6;
    assert(!visit(b) && !visit(c));
    g=visit(a);
    cut(g,a,1,3);
    search(g,2,3,true);
    commit();
    assert(g->moves.size()==4);
    assert(g->moves[0].always && g->moves[0].recut==1 && g->moves[0].firstDepth==-3);
    assert(g->moves[1].raised && g->moves[1].searched==1 && !g->moves[1].always);
    assert(g->moves[2].parent==1 && !g->moves[2].first);
    iteration=7;
    g=visit(a);
    search(g,1,4,false);
    commit();
    assert(!g->moves[0].always && g->moves[0].searched==1 && g->moves[0].firstDepth==-3);
    assert(g->moves[3].first==1 && g->moves[3].firstDepth==4);
    iteration=8;
    g=visit(a);
    search(g,3,5,true);
    cut(g,a,4,5);
    assert(!g->moves[2].raised && !g->moves[2].searched);
    report();
}
