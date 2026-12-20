    const int parentNumber = observe && !isMateScore(alpha) &&
        !isMateScore(beta) && alpha>=staticEval ? ++counter : 0;
    if (parentNumber) outcomes.push_back({depth,ply,alpha-staticEval,0,0});
    if (parentNumber && std::binary_search(chosen.begin(),chosen.end(),parentNumber)) {
        if (beta!=alpha+1 || activeSearch->lmrDepthReductions || activeSearch->useSyzygy)
            throw std::runtime_error("unexpected parent");
        static SearchContext::Impl fresh;
        static Move replayPv[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH];
        static int replayLength[MAX_SEARCH_DEPTH];
        if (fresh.tt.empty()) fresh.tt.resize(fresh.ttEntries);
        fresh.isolateTranspositionTable=true;
        fresh.searchParameters=activeSearch->searchParameters;
        fresh.lastValid=activeSearch->lastValid;
        fresh.lastReal=activeSearch->lastReal;
        fresh.lastIrreversible=activeSearch->lastIrreversible;
        fresh.drawHistoryInitialized=activeSearch->drawHistoryInitialized;
        fresh.nullDepth=activeSearch->nullDepth;
        fresh.drawHistory=activeSearch->drawHistory;
        SearchBinding binding(&fresh);
        pilotIteration=0;
        std::fprintf(ranks,"%d %d %d %d %d %d",parentNumber,depth,ply,alpha,staticEval,moveCount);
        for (int h=0;h<=2;++h) {
            // 0 = no cutoff, 1 = retained cutoff, 2 = omitted-only cutoff
            int result=0, tried=0;
            uint64_t nodesUsed=0;
            for (int group=0;group<=1 && !result;++group) {
                for (int j=0;j<moveCount;++j) {
                    const Move m=moves[j];
                    Position child=pos;
                    const auto info=historyMoveInfo(pos,m);
                    UndoState un;
                    doMove(child,m,un);
                    const bool check=inCheck(child,child.state.sideToMove);
                    const bool omit=j>0 && isQuietMove(pos,m) && !check;
                    if (omit!=bool(group)) continue;
                    ++tried;
                    int last=0,irr=0;
                    pushSearchHistory(child.state.hashKey,moveIsIrreversible(info,packCastling(child)),last,irr);
                    SearchNnueState state;
                    initSearchNnueState(child,state);
                    beginTTSearch();
                    clearSearchHeuristics();
                    SearchStats counters{};
                    uint64_t visited=0;
                    const int full=depth+h-1;
                    const bool ext=check && canExtendCheck(full,ply+1) &&
                        checkingMoveSEE(child,m,info.capturedPiece)>=0;
                    const int value=-alphaBeta(child,state,full,ply+1,0,-beta,-alpha,
                        false,true,allowDrawChecks,visited,counters,replayPv,replayLength,nullptr,ext);
                    nodesUsed+=visited;
                    popSearchHistory(last,irr);
                    if (value>alpha) {result=group+1; break;}
                }
            }
            std::fprintf(ranks," %d %d %llu",result,tried,(unsigned long long)nodesUsed);
        }
        std::fprintf(ranks,"\n");
        pilotIteration=10;
    }
