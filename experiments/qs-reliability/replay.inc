        if (observe && depth == 1 && i > 0 && quiet && !givesCheck &&
                alpha >= staticEval && !isMateScore(alpha) && !isMateScore(beta)) {
            if (searchDepth != 0 || reduced || extendCheck || beta != alpha + 1 ||
                    activeSearch->lmrDepthReductions || activeSearch->useSyzygy)
                throw std::runtime_error("unexpected D1 context");
            static SearchContext::Impl fresh;
            static Move replayPv[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH];
            static int replayLength[MAX_SEARCH_DEPTH];
            if (fresh.tt.empty()) fresh.tt.resize(fresh.ttEntries);
            fresh.isolateTranspositionTable = true;
            fresh.searchParameters = activeSearch->searchParameters;
            fresh.lastValid = activeSearch->lastValid;
            fresh.lastReal = activeSearch->lastReal;
            fresh.lastIrreversible = activeSearch->lastIrreversible;
            fresh.drawHistoryInitialized = activeSearch->drawHistoryInitialized;
            fresh.nullDepth = activeSearch->nullDepth;
            if (fresh.drawHistory.size() < activeSearch->drawHistory.size())
                fresh.drawHistory.resize(activeSearch->drawHistory.size());
            std::copy_n(activeSearch->drawHistory.begin(),fresh.lastValid+1,fresh.drawHistory.begin());
            SearchBinding binding(&fresh);
            pilotIteration = 0;
            unsigned char mask = score > alpha;
            for (int extra = 0; extra <= 3; ++extra) {
                beginTTSearch();
                clearSearchHeuristics();
                SearchStats counters{};
                uint64_t visited = 0;
                SearchLeaf replayLeaf{};
                Position child = pos;
                const int value = -alphaBeta(child,nnueState,extra,ply+1,childNnuePly,
                    -alpha-1,-alpha,false,true,allowDrawChecks,visited,counters,
                    replayPv,replayLength,&replayLeaf,false);
                if (value > alpha) mask |= 1u << (extra+1);
            }
            outcomes.push_back(mask);
            pilotIteration = 10;
        }
