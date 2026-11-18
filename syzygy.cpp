#include "engine.h"
#include "third_party/fathom/tbprobe.h"
#include "third_party/picosha2.h"
#include <algorithm>
#include <filesystem>
#include <fstream>

namespace {
SyzygyConfig config;
uint64_t generation = 0;
unsigned largest = 0;
}
bool configureSyzygy(const SyzygyConfig& requested, std::string& error) {
    // Caller must stop all searches before changing the shared table mappings.
    tb_free(); config = {}; largest = 0; ++generation; error.clear();
    if (requested.probeLimit < 0 || requested.probeLimit > 5) {
        error = "Syzygy probe limit must be 0..5"; return false;
    }
    if (requested.path.empty() || requested.probeLimit == 0) return true;
    try {
        if (!std::filesystem::is_directory(requested.path)) {
            error = "SyzygyPath is not a directory: " + requested.path; return false;
        }
        if (!tb_init(requested.path.c_str()) || TB_LARGEST == 0) {
            tb_free(); error = "No usable WDL tables in " + requested.path; return false;
        }
        config = requested; largest = std::min<unsigned>(TB_LARGEST, requested.probeLimit);
        return true;
    } catch (const std::exception& e) { tb_free(); error = e.what(); return false; }
}
bool syzygyAvailable() { return largest != 0; }
uint64_t syzygyGeneration() { return generation; }
int syzygyLargest() { return static_cast<int>(largest); }
bool syzygyEligible(const Position& pos) {
    return largest && pos.state.halfMove == 0 && pos.state.castlingRights == 0 &&
        __builtin_popcountll(pos.occupancyAll) <= static_cast<int>(largest);
}
SyzygyWdl probeSyzygyWdl(const Position& pos) {
    if (!syzygyEligible(pos)) return SyzygyWdl::Unavailable;
    const auto pieces = [&](int type) { return pos.pieceBitboards[WHITE][type] | pos.pieceBitboards[BLACK][type]; };
    const unsigned result = tb_probe_wdl(pos.occupancy[WHITE], pos.occupancy[BLACK],
        pieces(5), pieces(4), pieces(3), pieces(2), pieces(1), pieces(0),
        pos.state.halfMove, pos.state.castlingRights,
        pos.state.enPassant < 0 ? 0 : pos.state.enPassant, pos.state.sideToMove == WHITE);
    switch (result) {
        case TB_LOSS: return SyzygyWdl::Loss;
        case TB_BLESSED_LOSS: return SyzygyWdl::BlessedLoss;
        case TB_DRAW: return SyzygyWdl::Draw;
        case TB_CURSED_WIN: return SyzygyWdl::CursedWin;
        case TB_WIN: return SyzygyWdl::Win;
        default: return SyzygyWdl::Unavailable;
    }
}
SyzygyRootStatus rankSyzygyRootWdl(const Position& pos, const Move* legal, int count,
                                   SyzygyWdl* ranks) {
    if (!largest || pos.state.castlingRights ||
        __builtin_popcountll(pos.occupancyAll) > static_cast<int>(largest))
        return SyzygyRootStatus::Unavailable;
    if (count <= 0 || count >= TB_MAX_MOVES) return SyzygyRootStatus::Incomplete;

    const auto pieces = [&](int type) {
        return pos.pieceBitboards[WHITE][type] | pos.pieceBitboards[BLACK][type];
    };
    TbRootMoves probe;
    if (!tb_probe_root_wdl(pos.occupancy[WHITE], pos.occupancy[BLACK],
            pieces(5), pieces(4), pieces(3), pieces(2), pieces(1), pieces(0),
            pos.state.halfMove, pos.state.castlingRights,
            pos.state.enPassant < 0 ? 0 : pos.state.enPassant,
            pos.state.sideToMove == WHITE, true, &probe) ||
        probe.size != static_cast<unsigned>(count))
        return SyzygyRootStatus::Incomplete;

    std::fill_n(ranks, count, SyzygyWdl::Unavailable);
    for (unsigned i = 0; i < probe.size; ++i) {
        const auto& entry = probe.moves[i];
        SyzygyWdl wdl;
        switch (entry.tbRank) {
            case -1000: wdl = SyzygyWdl::Loss; break;
            case -899: wdl = SyzygyWdl::BlessedLoss; break;
            case 0: wdl = SyzygyWdl::Draw; break;
            case 899: wdl = SyzygyWdl::CursedWin; break;
            case 1000: wdl = SyzygyWdl::Win; break;
            default: return SyzygyRootStatus::Incomplete;
        }
        int match = -1;
        for (int j = 0; j < count; ++j) {
            const Move move = legal[j];
            const auto promo = move.promotion();
            // Piece indices run N/B/R/Q from 1 through 4. Fathom uses Q/R/B/N.
            const int tbPromo = promo == EMPTY ? TB_PROMOTES_NONE : 5 - pieceTypeIndex(promo);
            if (move.from() != TB_MOVE_FROM(entry.move) || move.to() != TB_MOVE_TO(entry.move) ||
                tbPromo != TB_MOVE_PROMOTES(entry.move)) continue;
            if (match >= 0) return SyzygyRootStatus::Incomplete;
            match = j;
        }
        if (match < 0 || ranks[match] != SyzygyWdl::Unavailable)
            return SyzygyRootStatus::Incomplete;
        ranks[match] = wdl;
    }
    return SyzygyRootStatus::Ranked;
}

int syzygyOutcome(SyzygyWdl result) {
    return result == SyzygyWdl::Win ? 1 : result == SyzygyWdl::Loss ? -1 : 0;
}
std::vector<SyzygyFile> syzygyFiles() {
    std::vector<SyzygyFile> files;
    if (!syzygyAvailable()) return files;
    for (const auto& item : std::filesystem::directory_iterator(config.path)) {
        if (item.path().extension() != ".rtbw" || !item.is_regular_file()) continue;
        std::ifstream stream(item.path(), std::ios::binary);
        if (!stream) throw std::runtime_error("Cannot read WDL file: " + item.path().string());
        picosha2::hash256_one_by_one hash;
        char buffer[65536];
        while (stream) { stream.read(buffer, sizeof(buffer)); hash.process(buffer, buffer + stream.gcount()); }
        if (!stream.eof()) throw std::runtime_error("Cannot hash WDL file: " + item.path().string());
        hash.finish();
        files.push_back({item.path().filename().string(), std::filesystem::file_size(item.path()), picosha2::get_hash_hex_string(hash)});
    }
    std::sort(files.begin(), files.end(), [](const SyzygyFile& a, const SyzygyFile& b) { return a.name < b.name; });
    return files;
}
