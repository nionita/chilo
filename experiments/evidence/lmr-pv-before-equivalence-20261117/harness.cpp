#include "search.cpp" // Benchmark-only access for untimed TT initialization.
#include <chrono>
#include <fstream>
#include <iostream>
#include <sstream>
int main(int argc,char**argv) {
 if(argc!=5)return 2;
 std::string error; if(!loadNnueWeightsFile(argv[1],error)){std::cerr<<error;return 2;}
 int depth=std::stoi(argv[3]); SearchLimits limits{};limits.depth=depth;
 if(std::string(argv[4])=="logquiet") {limits.parameters.lmrPvPolicy=LmrPvPolicy::SubtractOneBeforeClip;limits.parameters.lmrScheme=LmrScheme::LogQuiet;limits.parameters.futilityMaxDepth=5;limits.parameters.futilityMargins={0,0,40,158,488,754,0,0};}
 std::ifstream input(argv[2]);std::string fen;int index=0;
 // Initialize attack/eval tables and warm the search code before timing.
 Position warm=parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
 { SearchLimits w=limits;w.depth=5;searchBestMove(warm,w); }
 while(std::getline(input,fen)) {
  if(fen.empty())continue;
  Position p=parseFEN(fen),before=p;
  clearSearchCaches();activeSearch->tt.resize(TT_SIZE);resetDrawHistory(p);
  auto start=std::chrono::steady_clock::now();
  auto result=searchBestMove(p,limits);
  double ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count();
  if(!positionsEqual(p,before)||!result.completed||result.depth!=depth){std::cerr<<"incomplete/restoration "<<index;return 3;}
  std::cout<<"{\"index\":"<<index++<<",\"ns\":"<<uint64_t(ns)<<",\"depth\":"<<result.depth<<",\"nodes\":"<<result.nodes<<",\"completed_nodes\":"<<result.completedNodes<<",\"score\":"<<result.score<<",\"bestmove\":\""<<moveToUCI(result.bestMove)<<"\",\"pv\":\"";
  for(int i=0;i<result.pvLength;++i)std::cout<<moveToUCI(result.pv[i])<<' ';
  std::cout<<"\",\"legal\":\"";Move moves[MAX_MOVES];int n=genLegalMoves(p,moves);for(int i=0;i<n;++i)std::cout<<moveToUCI(moves[i])<<' ';
  std::cout<<"\",\"noisy\":\"";n=genLegalNoisyMoves(p,moves);for(int i=0;i<n;++i)std::cout<<moveToUCI(moves[i])<<' ';
  std::cout<<"\",\"stats\":[";
  std::cout<<result.stats.lmrReductions<<','<<result.stats.lmrResearches<<','<<result.stats.lmrInCheckReductions<<','<<result.stats.lmrPvReductions<<','<<result.stats.lmrPvResearches<<','<<result.stats.lmrPassedPawnReductions<<','<<result.stats.lmrPassedPawnResearches<<','<<result.stats.lmrPvClipLimitedMoves<<','<<result.stats.qnodes<<','<<result.stats.qcheckNodes<<','<<result.stats.qnormalNodes<<','<<result.stats.qMovesGenerated<<','<<result.stats.qSeeSkipped<<','<<result.stats.qDeltaSkipped<<','<<result.stats.qMovesSearched<<','<<result.stats.qStandPatCutoffs<<','<<result.stats.nonPvTtCutoffs<<','<<result.stats.nonPvCaptureCutoffs<<','<<result.stats.nonPvKillerCutoffs<<','<<result.stats.nonPvQuietCutoffs<<','<<result.stats.nonPvPromotionCutoffs<<','<<result.stats.nonPvOtherCutoffs<<','<<result.stats.nullMoveTries<<','<<result.stats.nullMoveCutoffs<<','<<result.stats.nullMoveTriesD2<<','<<result.stats.nullMoveCutoffsD2<<','<<result.stats.nullMoveTriesD3<<','<<result.stats.nullMoveCutoffsD3<<','<<result.stats.nullMoveTriesD4p<<','<<result.stats.nullMoveCutoffsD4p<<','<<result.stats.qCutoffs[0]<<','<<result.stats.qCutoffs[1]<<','<<result.stats.qCutoffs[2]<<','<<result.stats.qCutoffs[3]<<','<<result.stats.nonPvCutoffs[0]<<','<<result.stats.nonPvCutoffs[1]<<','<<result.stats.nonPvCutoffs[2]<<','<<result.stats.nonPvCutoffs[3]<<','<<result.stats.futilityPrunes[0]<<','<<result.stats.futilityPrunes[1]<<','<<result.stats.futilityPrunes[2]<<','<<result.stats.futilityPrunes[3]<<','<<result.stats.futilityPrunes[4]<<','<<result.stats.futilityPrunes[5]<<','<<result.stats.futilityPrunes[6]<<','<<result.stats.futilityPrunes[7]<<','<<result.stats.futilityPrunesInCheck[0]<<','<<result.stats.futilityPrunesInCheck[1]<<','<<result.stats.futilityPrunesInCheck[2]<<','<<result.stats.futilityPrunesInCheck[3]<<','<<result.stats.futilityPrunesInCheck[4]<<','<<result.stats.futilityPrunesInCheck[5]<<','<<result.stats.futilityPrunesInCheck[6]<<','<<result.stats.futilityPrunesInCheck[7]<<','<<result.stats.reverseFutilityTries[0]<<','<<result.stats.reverseFutilityTries[1]<<','<<result.stats.reverseFutilityTries[2]<<','<<result.stats.reverseFutilityTries[3]<<','<<result.stats.reverseFutilityTries[4]<<','<<result.stats.reverseFutilityTries[5]<<','<<result.stats.reverseFutilityTries[6]<<','<<result.stats.reverseFutilityTries[7]<<','<<result.stats.reverseFutilityTries[8]<<','<<result.stats.reverseFutilityTries[9]<<','<<result.stats.reverseFutilityTries[10]<<','<<result.stats.reverseFutilityTTHits[0]<<','<<result.stats.reverseFutilityTTHits[1]<<','<<result.stats.reverseFutilityTTHits[2]<<','<<result.stats.reverseFutilityTTHits[3]<<','<<result.stats.reverseFutilityTTHits[4]<<','<<result.stats.reverseFutilityTTHits[5]<<','<<result.stats.reverseFutilityTTHits[6]<<','<<result.stats.reverseFutilityTTHits[7]<<','<<result.stats.reverseFutilityTTHits[8]<<','<<result.stats.reverseFutilityTTHits[9]<<','<<result.stats.reverseFutilityTTHits[10]<<','<<result.stats.reverseFutilityCutoffs[0]<<','<<result.stats.reverseFutilityCutoffs[1]<<','<<result.stats.reverseFutilityCutoffs[2]<<','<<result.stats.reverseFutilityCutoffs[3]<<','<<result.stats.reverseFutilityCutoffs[4]<<','<<result.stats.reverseFutilityCutoffs[5]<<','<<result.stats.reverseFutilityCutoffs[6]<<','<<result.stats.reverseFutilityCutoffs[7]<<','<<result.stats.reverseFutilityCutoffs[8]<<','<<result.stats.reverseFutilityCutoffs[9]<<','<<result.stats.reverseFutilityCutoffs[10];
  std::cout<<"]}\n"<<std::flush;
 }
}
