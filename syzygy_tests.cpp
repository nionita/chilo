#include "engine.h"
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

void require(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }
int main(int argc, char** argv) {
    try {
        require(argc >= 2, "usage: syzygy_tests PATH [FEN ...]");
        std::string error;
        require(configureSyzygy({argv[1],5},error),error.c_str());
        if (argc > 2) {
            for(int i=2;i<argc;++i) {
                auto result=probeSyzygyWdl(parseFEN(argv[i]));
                // Stable diagnostic encoding: -2..2, or 99 unavailable.
                int wdl=result==SyzygyWdl::Unavailable?99:static_cast<int>(result)-3;
                std::cout << wdl << '\n';
            }
            return 0;
        }
        const char* rook="8/8/8/4k3/8/2K5/8/R7 w - - 0 1";
        Position p=parseFEN(rook);
        require(probeSyzygyWdl(p)==SyzygyWdl::Win,"KRK win");
        p.state.sideToMove=BLACK;
        require(probeSyzygyWdl(p)==SyzygyWdl::Loss,"KRK loss");
        p=parseFEN(rook);p.state.halfMove=1;
        require(probeSyzygyWdl(p)==SyzygyWdl::Unavailable,"clock eligibility");
        p=parseFEN(rook);p.state.castlingRights=1;
        require(probeSyzygyWdl(p)==SyzygyWdl::Unavailable,"castling eligibility");
        p=parseFEN("8/8/8/4k3/8/2K5/8/BN6 w - - 0 1");
        require(probeSyzygyWdl(p)==SyzygyWdl::Unavailable,"missing four-piece tables");
        p=parseFEN("8/8/8/4k3/8/2K5/8/BNR5 w - - 0 1");
        require(probeSyzygyWdl(p)==SyzygyWdl::Unavailable,"missing five-piece tables");
        for(auto wdl:{SyzygyWdl::Draw,SyzygyWdl::CursedWin,SyzygyWdl::BlessedLoss})
            require(syzygyOutcome(wdl)==0,"rule50 draw category");
        require(syzygyOutcome(SyzygyWdl::Win)==1 && syzygyOutcome(SyzygyWdl::Loss)==-1,"decisive mapping");
        SearchLimits limits{4,0,nullptr,nullptr};limits.useSyzygy=true;limits.collectBestMoveLeaf=true;
        limits.parameters.syzygySearchPolicy=SyzygySearchPolicy::Legacy;
        SearchContext context;
        const char* trade="r7/8/8/4k3/8/2K5/8/Q7 w - - 0 1";
        p=parseFEN(trade);const auto before=positionToFEN(p);const auto hash=p.state.hashKey;
        auto result=searchBestMove(context,p,limits);
        require(positionToFEN(p)==before && p.state.hashKey==hash,"search state restoration");
        require(result.hasMove && moveToUCI(result.bestMove)=="a1a8","capture into won KQK");
        require(result.stats.tbHits>0 && result.stats.tbCutoffs>0,"search probes/cutoffs");
        require(result.score>=SEARCH_TB_SCORE && !isMateScore(result.score),"WDL is not mate");
        require(!result.bestMoveHasEval,"no WDL sentinel training leaf");
        p=parseFEN("7k/5K2/8/8/8/8/8/R7 w - - 99 1");
        auto mate=searchBestMove(context,p,limits);
        require(mate.hasMove && isMateScore(mate.score) && mate.score>0,"mate takes priority at clock 100");
        // Reused context must not retain TB knowledge after disabling probing.
        limits.useSyzygy=false;p=parseFEN(trade);
        result=searchBestMove(context,p,limits);
        require(result.stats.tbHits==0 && result.score<SEARCH_TB_SCORE,"disabled TT invalidation");
        limits.useSyzygy=true;
        for(int clock:{0,97,1,98}) {
            p=parseFEN(rook);p.state.halfMove=clock;
            auto reused=searchBestMove(context,p,limits);
            SearchContext fresh;auto clean=searchBestMove(fresh,p,limits);
            require(reused.score==clean.score,"clock-sensitive TT reuse");
        }
        for(bool enabled:{true,false}) for(bool damping:{true,false,true}) {
            limits.useSyzygy=enabled;limits.parameters.rule50EvalDamping=damping;
            for(int clock:{0,50,99,1,97}) {
                p=parseFEN(rook);p.state.halfMove=clock;
                auto reused=searchBestMove(context,p,limits);
                SearchContext fresh;auto clean=searchBestMove(fresh,p,limits);
                require(reused.score==clean.score,"damping/TB/clock TT reuse");
            }
        }
        // Reconfigure while caller-owned contexts survive.
        require(configureSyzygy({"",5},error),"disable config");
        p=parseFEN(trade);result=searchBestMove(context,p,limits);
        require(result.stats.tbHits==0 && result.score<SEARCH_TB_SCORE,"config generation invalidation");
        require(configureSyzygy({argv[1],0},error) && !syzygyAvailable(),"limit zero disables");
        require(!configureSyzygy({argv[1],6},error) && !syzygyAvailable(),"invalid limit");
        require(configureSyzygy({argv[1],5},error),"re-enable");
        require(syzygyFiles().size()==5,"five WDL identities");
        std::cout << "Syzygy adapter/search tests passed\n";
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
