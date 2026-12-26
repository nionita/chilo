// One cold search per process. Track identities across completed iterations.
#pragma once
#include <cstdint>
#include <unordered_map>
#include <vector>
#include <array>
#include <map>
#include <iostream>

namespace persist {
struct Parent {
    uint64_t hash;
    int clock, ply;
    bool operator==(const Parent& x) const {
        return hash==x.hash && clock==x.clock && ply==x.ply;
    }
};
struct Hash {
    size_t operator()(Parent k) const { return k.hash ^ (uint64_t(k.clock)<<17) ^ k.ply; }
};
struct Event {
    int origin, depth, move;
    int parent=0, recut=0, searched=0, first=0, firstDepth=0;
    int pendingCuts=0, pendingSearch=0, pendingDepth=0;
    bool same=false, always=true, raised=false, pendingRaise=false;
};
struct Group {
    int calls=0;
    std::vector<Event> moves;
};
static std::unordered_map<Parent,Group,Hash> groups;
static int iteration=0, completed=0;
static int all[6][256]{}, full[6][256]{};

inline Group* visit(Parent key) {
    auto it=groups.find(key);
    if(it==groups.end()) return nullptr;
    ++it->second.calls;
    return &it->second;
}
inline void cut(Group*& g,Parent key,int m,int d) {
    ++all[d][key.ply];
    if(!g) g=&groups[key];
    bool seen=false;
    for(auto& e:g->moves) if(e.move==m) {
        seen |= e.depth==d;
        if(e.origin!=iteration) {
            ++e.pendingCuts;
            if(!e.pendingDepth) e.pendingDepth=-d;
        }
    }
    if(!seen) g->moves.push_back({iteration,d,m});
}
inline void search(Group* g,int m,int d,bool raised) {
    if(!g) return;
    for(auto& e:g->moves) if(e.move==m) {
        if(e.origin==iteration) e.same=true;
        else {
            ++e.pendingSearch;
            e.pendingRaise |= raised;
            if(!e.pendingDepth) e.pendingDepth=d;
        }
    }
}
inline void commit() {
    completed=iteration;
    for(int d=1;d<=5;++d) for(int p=0;p<256;++p) full[d][p]=all[d][p];
    for(auto& kv:groups) {
        auto& g=kv.second;
        if(!g.calls) continue;
        for(auto& e:g.moves) {
            if(e.origin==iteration) continue;
            e.parent+=g.calls;
            e.recut+=e.pendingCuts;
            e.searched+=e.pendingSearch;
            e.always &= e.pendingCuts==g.calls;
            e.raised |= e.pendingRaise;
            if(!e.first && e.pendingDepth) {
                e.first=iteration-e.origin;
                e.firstDepth=e.pendingDepth;
            }
            e.pendingCuts=e.pendingSearch=e.pendingDepth=0;
            e.pendingRaise=false;
        }
        g.calls=0;
    }
}
inline void report() {
    // columns documented in README.md
    std::map<std::array<int,2>,std::array<int,12>> cells;
    std::map<std::array<int,4>,int> transitions;
    for(int d=1;d<=5;++d) for(int p=0;p<256;++p) if(all[d][p]) {
        auto& c=cells[{d,p}];
        c[0]=all[d][p]; c[1]=full[d][p];
    }
    for(const auto& kv:groups) for(const auto& e:kv.second.moves) {
        if(e.origin>completed) continue;
        const int p=kv.first.ply;
        auto& c=cells[{e.depth,p}];
        ++c[2];
        if(e.origin==completed) { ++c[3]; continue; }
        c[4]+=e.same;
        if(!e.parent) ++c[5];
        else if(!e.first) ++c[6];
        else {
            if(!e.searched) ++c[7];
            else ++c[8];
            c[9]+=e.recut>0;
            c[10]+=e.always;
            c[11]+=e.raised;
            ++transitions[{e.depth,p,e.first,e.firstDepth}];
        }
    }
    for(const auto& row:cells) {
        std::cout<<"cell";
        for(auto a:row.first) std::cout<<" "<<a;
        for(auto a:row.second) std::cout<<" "<<a;
        std::cout<<"\n";
    }
    for(const auto& row:transitions) {
        std::cout<<"next";
        for(auto a:row.first) std::cout<<" "<<a;
        std::cout<<" "<<row.second<<"\n";
    }
}
}
