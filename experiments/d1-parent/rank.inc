    const int parentNumber = observe && depth==1 && !isMateScore(alpha) &&
        !isMateScore(beta) && alpha>=staticEval ? ++counter : 0;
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
        std::fprintf(ranks,"P %d %d %d %d %d %d %s\n",parentNumber,ply,alpha,staticEval,
                     moveCount,fresh.nullDepth,positionToFEN(pos).c_str());
        for (int j=0;j<moveCount;++j) {
            const Move m=moves[j];
            Position child=pos;
            const auto info=historyMoveInfo(pos,m);
            UndoState un;
            doMove(child,m,un);
            int last=0, irr=0;
            pushSearchHistory(child.state.hashKey,moveIsIrreversible(info,packCastling(child)),last,irr);
            const bool check=inCheck(child,child.state.sideToMove);
            const bool omit=j>0 && isQuietMove(pos,m) && !check;
            std::fprintf(ranks,"%s %d",moveToUCI(m).c_str(),int(omit));
            SearchNnueState state;
            initSearchNnueState(child,state);
            for (int extra=0;extra<=3;++extra) {
                beginTTSearch();
                clearSearchHeuristics();
                SearchStats counters{};
                uint64_t visited=0;
                const bool ext=check && canExtendCheck(extra,ply+1) &&
                    checkingMoveSEE(child,m,info.capturedPiece)>=0;
                Position copy=child;
                const int value=-alphaBeta(copy,state,extra,ply+1,0,-INF_SCORE,INF_SCORE,
                    true,true,allowDrawChecks,visited,counters,replayPv,replayLength,nullptr,ext);
                std::fprintf(ranks," %d",value);
            }
            popSearchHistory(last,irr);
            std::fprintf(ranks,"\n");
        }
        pilotIteration=10;
    }
