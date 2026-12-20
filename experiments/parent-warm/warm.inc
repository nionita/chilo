    auto loop = [&](int depth, int alpha, Position& pos, bool replay, bool mask,
                    uint64_t& nodes, SearchStats& stats, Move pvTable[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH],
                    int pvLength[MAX_SEARCH_DEPTH], SearchLeaf* leaf, int& cutoffKind)->int {
        Move bestMove = moves[0];
        SearchLeaf bestLeaf{};
LOOP_BODY
    };
    if (parentNumber && std::binary_search(chosen.begin(),chosen.end(),parentNumber)) {
        if (beta!=alpha+1 || activeSearch->lmrDepthReductions || activeSearch->useSyzygy ||
            activeSearch->useDeadline || activeSearch->searchParameters.futilityMaxDepth || recording)
            throw std::runtime_error("unexpected parent");
        std::fprintf(ranks,"%d %d %d %d %d %d",parentNumber,depth,ply,alpha,staticEval,moveCount);
        static Move replayPv[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH];
        static int replayLength[MAX_SEARCH_DEPTH];
        auto& ctx=*activeSearch;
        static decltype(ctx.killers) killers;
        static decltype(ctx.history) history;
        std::memcpy(killers,ctx.killers,sizeof killers);
        std::memcpy(history,ctx.history,sizeof history);
        const auto limit=ctx.nodeLimit, used=ctx.nodesSearched;
        const int valid=ctx.lastValid, irr=ctx.lastIrreversible, nulls=ctx.nullDepth;
        ctx.nodeLimit=0;
        pilotIteration=0;
        recording=true;
        for(int h=0;h<=2;++h) {
            for(int mask=0;mask<=1;++mask) {
                int kind=0;
                Position copy=pos;
                SearchStats counters{};
                uint64_t visited=0;
                int value=loop(depth+h,alpha,copy,true,mask,visited,counters,replayPv,replayLength,nullptr,kind);
                if(value!=(kind ? beta : alpha) || (mask && kind==2) ||
                   ctx.lastValid!=valid || ctx.lastIrreversible!=irr || ctx.nullDepth!=nulls ||
                   copy.state.hashKey!=pos.state.hashKey || shouldStop())
                    throw std::runtime_error("replay state mismatch");
                std::fprintf(ranks," %d %llu %llu",kind,(unsigned long long)visited,
                             (unsigned long long)counters.lmrReductions);
                for(auto it=journal.rbegin();it!=journal.rend();++it) *it->first=it->second;
                journal.clear();
                std::memcpy(ctx.killers,killers,sizeof killers);
                std::memcpy(ctx.history,history,sizeof history);
                ctx.nodesSearched=used;
            }
        }
        recording=false;
        pilotIteration=10;
        ctx.nodeLimit=limit;
        std::fprintf(ranks,"\n");
    }
    int actualKind=0;
    return loop(depth,alpha,pos,false,false,nodes,stats,pvTable,pvLength,leaf,actualKind);
