#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

enum { PAWN = 1, KNIGHT, BISHOP, ROOK, QUEEN, KING };
const int VALUE[7] = {0, 100, 300, 320, 500, 900, 0};
const int INF = 30000, MATE = 29000, MAXPLY = 64;

struct Move {
    int from = 0, to = 0, promo = 0;
    bool operator==(const Move &o) const { return from == o.from && to == o.to && promo == o.promo; }
};

struct MoveList {
    Move items[256];
    int size = 0;
    void push_back(const Move &m) { items[size++] = m; }
    Move *begin() { return items; }
    Move *end() { return items + size; }
};

struct Position {
    int board[64] = {0};
    int side = 1, castle = 15, ep = -1, half = 0;
};

const int KN[8][2] = {{2,1},{2,-1},{-2,1},{-2,-1},{1,2},{1,-2},{-1,2},{-1,-2}};
const int DIR[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};

bool inside(int r, int c) { return r >= 0 && r < 8 && c >= 0 && c < 8; }

bool attacked(const Position &p, int sq, int by) {
    int r = sq / 8, c = sq % 8;
    for (int dc : {-1, 1})
        if (inside(r + by, c + dc) && p.board[(r + by) * 8 + c + dc] == by * PAWN) return true;
    for (auto &d : KN)
        if (inside(r + d[0], c + d[1]) && p.board[(r + d[0]) * 8 + c + d[1]] == by * KNIGHT) return true;
    for (int i = 0; i < 8; i++) {
        int y = r + DIR[i][0], x = c + DIR[i][1], steps = 1;
        while (inside(y, x)) {
            int piece = p.board[y * 8 + x] * by;
            if (p.board[y * 8 + x]) {
                if (piece == QUEEN || (piece == (i < 4 ? ROOK : BISHOP)) || (piece == KING && steps == 1)) return true;
                break;
            }
            y += DIR[i][0];
            x += DIR[i][1];
            steps++;
        }
    }
    return false;
}

bool inCheck(const Position &p, int side) {
    for (int s = 0; s < 64; s++)
        if (p.board[s] == side * KING) return attacked(p, s, -side);
    return true;
}

template <class List>
void generate(const Position &p, List &moves) {
    int side = p.side;
    for (int s = 0; s < 64; s++) {
        int piece = p.board[s] * side;
        if (piece <= 0) continue;
        int r = s / 8, c = s % 8;
        auto add = [&](int t) {
            if (std::abs(p.board[t]) == KING) return;
            if (piece == PAWN && (t / 8 == 0 || t / 8 == 7))
                for (int pr : {QUEEN, KNIGHT, ROOK, BISHOP}) moves.push_back({s, t, pr});
            else
                moves.push_back({s, t, 0});
        };
        if (piece == PAWN) {
            int nr = r - side;
            if (!inside(nr, c)) continue;
            if (!p.board[nr * 8 + c]) {
                add(nr * 8 + c);
                if (r == (side == 1 ? 6 : 1) && !p.board[(nr - side) * 8 + c]) add((nr - side) * 8 + c);
            }
            for (int dc : {-1, 1}) {
                if (!inside(nr, c + dc)) continue;
                int t = nr * 8 + c + dc;
                if (p.board[t] * side < 0 || (t == p.ep && !p.board[t])) add(t);
            }
        } else if (piece == KNIGHT || piece == KING) {
            const int (*offsets)[2] = piece == KNIGHT ? KN : DIR;
            for (int i = 0; i < 8; i++) {
                int y = r + offsets[i][0], x = c + offsets[i][1];
                if (inside(y, x) && p.board[y * 8 + x] * side <= 0) add(y * 8 + x);
            }
        } else {
            for (int i = piece == BISHOP ? 4 : 0; i < (piece == ROOK ? 4 : 8); i++) {
                int y = r + DIR[i][0], x = c + DIR[i][1];
                while (inside(y, x)) {
                    int t = y * 8 + x;
                    if (p.board[t] * side <= 0) add(t);
                    if (p.board[t]) break;
                    y += DIR[i][0];
                    x += DIR[i][1];
                }
            }
        }
    }
    int home = side == 1 ? 60 : 4, bit = side == 1 ? 1 : 4;
    const int *b = p.board;
    if ((p.castle & (bit * 3)) && b[home] == side * KING && !attacked(p, home, -side)) {
        if ((p.castle & bit) && b[home + 3] == side * ROOK && !b[home + 1] && !b[home + 2] &&
            !attacked(p, home + 1, -side) && !attacked(p, home + 2, -side))
            moves.push_back({home, home + 2, 0});
        if ((p.castle & (bit * 2)) && b[home - 4] == side * ROOK && !b[home - 1] && !b[home - 2] && !b[home - 3] &&
            !attacked(p, home - 1, -side) && !attacked(p, home - 2, -side))
            moves.push_back({home, home - 2, 0});
    }
}

int rightsMask(int s) {
    switch (s) {
        case 60: return 12;
        case 63: return 14;
        case 56: return 13;
        case 4: return 3;
        case 7: return 11;
        case 0: return 7;
    }
    return 15;
}

Position make(const Position &p, const Move &m) {
    Position n = p;
    int piece = p.board[m.from], kind = std::abs(piece), captured = p.board[m.to];
    n.board[m.to] = m.promo ? p.side * m.promo : piece;
    n.board[m.from] = 0;
    n.ep = -1;
    if (kind == PAWN) {
        if (m.to == p.ep && !captured && m.from % 8 != m.to % 8) {
            n.board[m.to + 8 * p.side] = 0;
        } else if (std::abs(m.from - m.to) == 16) {
            int r = m.to / 8, c = m.to % 8;
            for (int dc : {-1, 1})
                if (inside(r, c + dc) && p.board[r * 8 + c + dc] == -p.side * PAWN) n.ep = (m.from + m.to) / 2;
        }
    }
    if (kind == KING && std::abs(m.from - m.to) == 2) {
        int from = m.to > m.from ? m.from + 3 : m.from - 4;
        int to = m.to > m.from ? m.from + 1 : m.from - 1;
        n.board[to] = n.board[from];
        n.board[from] = 0;
    }
    n.castle &= rightsMask(m.from) & rightsMask(m.to);
    n.half = (kind == PAWN || captured) ? 0 : p.half + 1;
    n.side = -p.side;
    return n;
}

uint64_t ZP[13][64], ZC[16], ZE[65], ZS;

void initHash() {
    std::mt19937_64 rng(2026);
    for (auto &row : ZP)
        for (auto &v : row) v = rng();
    for (auto &v : ZC) v = rng();
    for (auto &v : ZE) v = rng();
    ZS = rng();
}

uint64_t hashOf(const Position &p) {
    uint64_t h = ZC[p.castle] ^ ZE[p.ep + 1];
    if (p.side < 0) h ^= ZS;
    for (int s = 0; s < 64; s++)
        if (p.board[s]) h ^= ZP[p.board[s] + 6][s];
    return h;
}

struct Net {
    std::vector<float> w;

    bool load(const std::string &path) {
        std::ifstream file(path, std::ios::binary);
        std::vector<float> data(768 * 64 + 128);
        if (!file.read(reinterpret_cast<char *>(data.data()), data.size() * sizeof(float))) return false;
        w = data;
        return true;
    }

    float correction(const Position &p) const {
        float hidden[64];
        std::copy(w.begin() + 768 * 64, w.begin() + 768 * 64 + 64, hidden);
        for (int s = 0; s < 64; s++) {
            int piece = p.board[s] * p.side;
            if (!piece) continue;
            int index = ((piece > 0 ? 0 : 6) + std::abs(piece) - 1) * 64 + (p.side == 1 ? s : s ^ 56);
            for (int h = 0; h < 64; h++) hidden[h] += w[index * 64 + h];
        }
        float out = 0;
        for (int h = 0; h < 64; h++)
            out += std::min(std::max(hidden[h], 0.0f), 1.0f) * w[768 * 64 + 64 + h];
        return 0.5f * std::tanh(out);
    }
};

const Net *net = nullptr;

int staticEval(const Position &p) {
    static const int MG[7] = {0, 90, 320, 335, 480, 950, 0};
    static const int EG[7] = {0, 120, 300, 320, 520, 950, 0};
    static const int PHASE[7] = {0, 0, 1, 1, 2, 4, 0};
    static const int ATTACK[7] = {0, 0, 2, 2, 3, 5, 0};
    static const int PASS_MG[8] = {0, 5, 10, 15, 30, 50, 80, 0};
    static const int PASS_EG[8] = {0, 15, 20, 35, 60, 100, 150, 0};

    int pawns[2][10] = {{0}}, king[2] = {-1, -1}, queens[2] = {0, 0};
    int bishops[2] = {0, 0}, total[2] = {0, 0};
    for (int s = 0; s < 64; s++) {
        int piece = p.board[s];
        if (!piece) continue;
        int i = piece > 0 ? 0 : 1, kind = std::abs(piece);
        if (kind == PAWN) pawns[i][s % 8 + 1]++;
        else if (kind == KING) king[i] = s;
        else total[i] += VALUE[kind];
        if (kind == QUEEN) queens[i]++;
        if (kind == BISHOP) bishops[i]++;
    }

    int mg = 0, eg = 0, phase = 0, attackers[2] = {0, 0}, weight[2] = {0, 0};
    for (int s = 0; s < 64; s++) {
        int piece = p.board[s];
        if (!piece) continue;
        int i = piece > 0 ? 0 : 1, side = piece > 0 ? 1 : -1, kind = std::abs(piece);
        int sq = side == 1 ? s : s ^ 56, r = sq / 8, c = sq % 8;
        int centre = std::min(r, 7 - r) + std::min(c, 7 - c);
        int m = MG[kind], e = EG[kind];
        phase += PHASE[kind];

        int mobility = 0;
        bool hits = false;
        if (kind > PAWN && kind < KING && king[1 - i] >= 0) {
            int kr = king[1 - i] / 8, kc = king[1 - i] % 8;
            auto visit = [&](int y, int x) {
                if (p.board[y * 8 + x] * side <= 0) mobility++;
                if (std::abs(y - kr) <= 1 && std::abs(x - kc) <= 1) hits = true;
            };
            int y0 = s / 8, x0 = s % 8;
            if (kind == KNIGHT) {
                for (auto &d : KN)
                    if (inside(y0 + d[0], x0 + d[1])) visit(y0 + d[0], x0 + d[1]);
            } else {
                for (int d = kind == BISHOP ? 4 : 0; d < (kind == ROOK ? 4 : 8); d++) {
                    int y = y0 + DIR[d][0], x = x0 + DIR[d][1];
                    while (inside(y, x)) {
                        visit(y, x);
                        if (p.board[y * 8 + x]) break;
                        y += DIR[d][0];
                        x += DIR[d][1];
                    }
                }
            }
            if (hits) {
                attackers[i]++;
                weight[i] += ATTACK[kind];
            }
        }

        if (kind == PAWN) {
            int adv = 6 - r, f = c + 1;
            m += adv * ((c == 3 || c == 4) ? 9 : (c == 2 || c == 5) ? 3 : 0);
            e += adv * 6;
            if (!pawns[i][f - 1] && !pawns[i][f + 1]) { m -= 12; e -= 15; }
            if (pawns[i][f] > 1) { m -= 8; e -= 15; }
            bool passed = true;
            for (int y = s / 8 - side; y >= 0 && y < 8 && passed; y -= side)
                for (int x = std::max(s % 8 - 1, 0); x <= std::min(s % 8 + 1, 7); x++)
                    if (p.board[y * 8 + x] == -side * PAWN) passed = false;
            if (passed) { m += PASS_MG[adv + 1]; e += PASS_EG[adv + 1]; }
        } else if (kind == KNIGHT) {
            m += 10 * (centre - 3) + 4 * (mobility - 4);
            e += 7 * (centre - 3) + 4 * (mobility - 4);
        } else if (kind == BISHOP) {
            m += 5 * (centre - 3) + 4 * (mobility - 6) - (r == 7 ? 12 : 0);
            e += 4 * (centre - 3) + 5 * (mobility - 6);
        } else if (kind == ROOK) {
            m += 2 * (mobility - 7);
            e += 4 * (mobility - 7);
            if (!pawns[i][c + 1]) {
                m += pawns[1 - i][c + 1] ? 12 : 25;
                e += pawns[1 - i][c + 1] ? 8 : 10;
            }
            if (r == 1) { m += 20; e += 25; }
        } else if (kind == QUEEN) {
            m += mobility - 14;
            e += 2 * (mobility - 14) + 3 * (centre - 3);
        } else {
            int home = side == 1 ? 7 : 0, row = s / 8, col = s % 8;
            m += r == 7 ? 0 : r == 6 ? -25 : -50;
            e += 12 * (centre - 3);
            if (queens[1 - i]) {
                int bit = side == 1 ? 1 : 4;
                m += ((p.castle & bit) ? 20 : 0) + ((p.castle & (bit * 2)) ? 20 : 0);
                if (row == home && (col <= 2 || col >= 6)) {
                    m += 30;
                    for (int x = std::max(col - 1, 0); x <= std::min(col + 1, 7); x++) {
                        if (p.board[(home - side) * 8 + x] == side * PAWN) m += 18;
                        else if (p.board[(home - 2 * side) * 8 + x] == side * PAWN) m += 9;
                        if (!pawns[i][x + 1]) m -= 15;
                    }
                }
            }
        }
        mg += side * m;
        eg += side * e;
    }

    for (int i = 0; i < 2; i++) {
        int side = i == 0 ? 1 : -1;
        if (bishops[i] >= 2) { mg += side * 30; eg += side * 50; }
        if (attackers[i] >= 2 && queens[i]) mg += side * std::min(2 * weight[i] * weight[i], 250);
    }

    phase = std::min(phase, 24);
    int score = (mg * phase + eg * (24 - phase)) / 24;
    int lead = score > 0 ? 0 : 1;
    bool noPawns = true;
    for (int f = 1; f <= 8; f++)
        if (pawns[lead][f]) noPawns = false;
    if (noPawns && total[lead] - total[1 - lead] <= 320) score /= 4;
    return score * p.side + 10;
}

uint64_t hashOf(const Position &p);

struct Cached {
    uint64_t key = 0;
    int score = 0;
};

std::vector<Cached> evalCache(1 << 16);

int cachedEval(const Position &p) {
    uint64_t key = hashOf(p);
    Cached &slot = evalCache[key & (evalCache.size() - 1)];
    if (slot.key != key) slot = {key, staticEval(p)};
    return slot.score;
}

int evaluate(const Position &p) {
    int score = cachedEval(p);
    if (net) score += static_cast<int>(100 * net->correction(p));
    return score;
}

struct Entry {
    uint64_t key = 0;
    int score = 0, depth = -1, flag = 0;
    Move move;
};

std::vector<Entry> table(1 << 20);
std::unordered_set<uint64_t> history;
std::vector<uint64_t> path;
Move killers[MAXPLY][2];
long long nodes = 0, nodeLimit = 0;
bool stopped = false, canStop = false;
std::chrono::steady_clock::time_point deadline;

bool timeUp() {
    ++nodes;
    if (!canStop) return stopped;
    if (nodeLimit) {
        if (nodes >= nodeLimit) stopped = true;
    } else if ((nodes & 1023) == 0 && std::chrono::steady_clock::now() > deadline) {
        stopped = true;
    }
    return stopped;
}

template <class List>
void order(const Position &p, List &moves, const Move &first, int ply) {
    auto score = [&](const Move &m) {
        if (m == first) return 1000000;
        int victim = std::abs(p.board[m.to]);
        if (victim) return 100000 + VALUE[victim] * 10 - VALUE[std::abs(p.board[m.from])];
        if (m.promo) return 90000 + VALUE[m.promo];
        if (m == killers[ply][0] || m == killers[ply][1]) return 80000;
        return 0;
    };
    int values[256], count = 0;
    Move *items = &*moves.begin();
    for (const Move &m : moves) values[count++] = score(m);
    for (int i = 1; i < count; i++) {
        Move move = items[i];
        int value = values[i], j = i - 1;
        for (; j >= 0 && values[j] < value; j--) {
            items[j + 1] = items[j];
            values[j + 1] = values[j];
        }
        items[j + 1] = move;
        values[j + 1] = value;
    }
}

int quiesce(const Position &p, int alpha, int beta, int ply) {
    if (timeUp()) return 0;
    int best = evaluate(p);
    if (best >= beta || ply >= MAXPLY - 1) return best;
    alpha = std::max(alpha, best);
    MoveList moves;
    generate(p, moves);
    order(p, moves, Move(), ply);
    for (const Move &m : moves) {
        if (!p.board[m.to] && m.promo != QUEEN) continue;
        Position n = make(p, m);
        if (inCheck(n, p.side)) continue;
        int score = -quiesce(n, -beta, -alpha, ply + 1);
        if (score > best) best = score;
        alpha = std::max(alpha, score);
        if (alpha >= beta) break;
    }
    return best;
}

bool hasPieces(const Position &p) {
    for (int piece : p.board) {
        int kind = piece * p.side;
        if (kind > PAWN && kind < KING) return true;
    }
    return false;
}

int negamax(const Position &p, int depth, int alpha, int beta, int ply, bool allowNull = true) {
    if (timeUp()) return 0;
    uint64_t key = hashOf(p);
    if (p.half >= 100 || history.count(key) || std::find(path.begin(), path.end(), key) != path.end()) return 0;
    bool check = inCheck(p, p.side);
    if (check) depth++;
    if (depth <= 0 || ply >= MAXPLY - 1) return quiesce(p, alpha, beta, ply);

    Entry &entry = table[key & (table.size() - 1)];
    Move first;
    if (entry.key == key) {
        first = entry.move;
        int s = entry.score;
        if (s > MATE - MAXPLY) s -= ply;
        if (s < -MATE + MAXPLY) s += ply;
        if (entry.depth >= depth &&
            (entry.flag == 0 || (entry.flag == 1 && s >= beta) || (entry.flag == 2 && s <= alpha)))
            return s;
    }

    if (!check && beta - alpha == 1 && std::abs(beta) < MATE - MAXPLY) {
        int stand = evaluate(p);
        if (depth <= 3 && stand - 120 * depth >= beta) return stand;
        if (allowNull && depth >= 3 && stand >= beta && hasPieces(p)) {
            Position n = p;
            n.side = -p.side;
            n.ep = -1;
            path.push_back(key);
            int score = -negamax(n, depth - 3 - depth / 6, -beta, -beta + 1, ply + 1, false);
            path.pop_back();
            if (stopped) return 0;
            if (score >= beta) return beta;
        }
    }

    MoveList moves;
    generate(p, moves);
    order(p, moves, first, ply);
    int count = 0;
    int best = -INF, original = alpha;
    Move bestMove;
    path.push_back(key);
    for (const Move &m : moves) {
        Position n = make(p, m);
        if (inCheck(n, p.side)) continue;
        int score;
        if (++count == 1) {
            score = -negamax(n, depth - 1, -beta, -alpha, ply + 1);
        } else {
            int reduction = 0;
            if (depth >= 3 && count > 4 && !check && !p.board[m.to] && !m.promo &&
                !(m == killers[ply][0]) && !(m == killers[ply][1]) && !inCheck(n, n.side))
                reduction = count > 12 ? 2 : 1;
            score = -negamax(n, depth - 1 - reduction, -alpha - 1, -alpha, ply + 1);
            if (score > alpha && reduction)
                score = -negamax(n, depth - 1, -alpha - 1, -alpha, ply + 1);
            if (score > alpha && score < beta)
                score = -negamax(n, depth - 1, -beta, -alpha, ply + 1);
        }
        if (score > best) {
            best = score;
            bestMove = m;
        }
        alpha = std::max(alpha, score);
        if (alpha >= beta) {
            if (!p.board[m.to] && !(m == killers[ply][0])) {
                killers[ply][1] = killers[ply][0];
                killers[ply][0] = m;
            }
            break;
        }
    }
    path.pop_back();
    if (stopped) return 0;
    if (best == -INF) return check ? -MATE + ply : 0;

    int stored = best;
    if (stored > MATE - MAXPLY) stored += ply;
    if (stored < -MATE + MAXPLY) stored -= ply;
    entry = {key, stored, depth, best >= beta ? 1 : best <= original ? 2 : 0, bestMove};
    return best;
}

long long perft(const Position &p, int depth) {
    if (depth == 0) return 1;
    std::vector<Move> moves;
    generate(p, moves);
    long long total = 0;
    for (const Move &m : moves) {
        Position n = make(p, m);
        if (!inCheck(n, p.side)) total += perft(n, depth - 1);
    }
    return total;
}

std::vector<Move> legalMoves(const Position &p) {
    std::vector<Move> moves, legal;
    generate(p, moves);
    for (const Move &m : moves)
        if (!inCheck(make(p, m), p.side)) legal.push_back(m);
    return legal;
}

struct Result {
    Move move;
    int score = 0, depth = 0;
};

Result think(const Position &root, std::vector<Move> legal, int moveTime, long long limit) {
    nodes = 0;
    nodeLimit = limit;
    stopped = false;
    path.clear();
    path.push_back(hashOf(root));
    for (auto &pair : killers) pair[0] = pair[1] = Move();
    deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(moveTime);

    Result result;
    result.move = legal[0];
    for (int depth = 1; depth < MAXPLY && !stopped; depth++) {
        canStop = depth > 1;
        order(root, legal, result.move, 0);
        int alpha = -INF;
        Move current = legal[0];
        for (const Move &m : legal) {
            Position child = make(root, m);
            int score;
            if (alpha == -INF) {
                score = -negamax(child, depth - 1, -INF, INF, 1);
            } else {
                score = -negamax(child, depth - 1, -alpha - 1, -alpha, 1);
                if (score > alpha && !stopped) score = -negamax(child, depth - 1, -INF, -alpha, 1);
            }
            if (stopped) break;
            if (score > alpha) {
                alpha = score;
                current = m;
            }
        }
        if (stopped) break;
        result = {current, alpha, depth};
        if (std::abs(alpha) > MATE - MAXPLY) break;
        if (!limit && std::chrono::steady_clock::now() > deadline) break;
    }
    return result;
}

Position startPosition() {
    Position p;
    const int back[8] = {ROOK, KNIGHT, BISHOP, QUEEN, KING, BISHOP, KNIGHT, ROOK};
    for (int i = 0; i < 8; i++) {
        p.board[i] = -back[i];
        p.board[8 + i] = -PAWN;
        p.board[48 + i] = PAWN;
        p.board[56 + i] = back[i];
    }
    return p;
}

bool insufficient(const Position &p) {
    int minor = 0;
    for (int piece : p.board) {
        int kind = std::abs(piece);
        if (kind == PAWN || kind == ROOK || kind == QUEEN) return false;
        if (kind == KNIGHT || kind == BISHOP) minor++;
    }
    return minor <= 1;
}

Position opening(std::mt19937 &rng) {
    while (true) {
        Position p = startPosition();
        for (int ply = 0; ply < 8; ply++) {
            std::vector<Move> moves = legalMoves(p);
            if (moves.empty()) break;
            p = make(p, moves[rng() % moves.size()]);
        }
        if (!legalMoves(p).empty()) return p;
    }
}

struct Sample {
    Position position;
    int stat, score;
};

double playGame(Position p, const Net *white, const Net *black, long long limit, std::vector<Sample> *samples) {
    std::vector<uint64_t> seen;
    history.clear();
    std::fill(table.begin(), table.end(), Entry());
    int decided = 0;

    for (int ply = 0; ply < 300; ply++) {
        std::vector<Move> legal = legalMoves(p);
        bool check = inCheck(p, p.side);
        if (legal.empty()) return check ? (p.side == 1 ? 0.0 : 1.0) : 0.5;
        uint64_t key = hashOf(p);
        if (p.half >= 100 || insufficient(p) || std::count(seen.begin(), seen.end(), key) >= 2) return 0.5;

        net = p.side == 1 ? white : black;
        if (white != black) std::fill(table.begin(), table.end(), Entry());
        Result r = think(p, legal, 0, limit);

        if (samples && !check && !p.board[r.move.to] && std::abs(r.score) < 2000)
            samples->push_back({p, staticEval(p), r.score});

        int whiteScore = r.score * p.side;
        if (whiteScore > 1500) decided = std::max(decided, 0) + 1;
        else if (whiteScore < -1500) decided = std::min(decided, 0) - 1;
        else decided = 0;
        if (std::abs(decided) >= 4) return decided > 0 ? 1.0 : 0.0;

        seen.push_back(key);
        history.insert(key);
        p = make(p, r.move);
    }
    return 0.5;
}

void generateData(int games, long long limit, unsigned seed, const Net *current) {
    std::mt19937 rng(seed);
    for (int game = 0; game < games; game++) {
        std::vector<Sample> samples;
        double result = playGame(opening(rng), current, current, limit, &samples);
        for (const Sample &sample : samples) {
            const Position &p = sample.position;
            for (int piece : p.board) std::cout << piece << ' ';
            std::cout << p.side << ' ' << sample.stat << ' ' << sample.score << ' '
                      << (p.side == 1 ? result : 1 - result) << '\n';
        }
    }
}

void playMatch(int games, long long limit, unsigned seed, const Net *fresh, const Net *old) {
    std::mt19937 rng(seed);
    double points = 0;
    Position start;
    for (int game = 0; game < games; game++) {
        if (game % 2 == 0) {
            start = opening(rng);
            points += playGame(start, fresh, old, limit, nullptr);
        } else {
            points += 1 - playGame(start, old, fresh, limit, nullptr);
        }
    }
    std::cout << points << std::endl;
}

int main(int argc, char **argv) {
    initHash();
    std::string mode = argc > 1 ? argv[1] : "";

    if ((mode == "gen" && argc > 5) || (mode == "match" && argc > 6)) {
        table.resize(1 << 15);
        int games = std::atoi(argv[2]);
        long long limit = std::atoll(argv[3]);
        unsigned seed = static_cast<unsigned>(std::atoll(argv[4]));
        static Net first, second;
        const Net *a = first.load(argv[5]) ? &first : nullptr;
        if (mode == "gen") {
            generateData(games, limit, seed, a);
        } else {
            const Net *b = second.load(argv[6]) ? &second : nullptr;
            playMatch(games, limit, seed, a, b);
        }
        return 0;
    }

    int moveTime = argc > 1 ? std::atoi(argv[1]) : 2000;
    int perftDepth = argc > 2 ? std::atoi(argv[2]) : 0;

    std::vector<Position> positions;
    std::string line;
    while (std::getline(std::cin, line)) {
        std::istringstream in(line);
        Position p;
        for (int &piece : p.board) in >> piece;
        if (in >> p.side >> p.castle >> p.ep >> p.half) positions.push_back(p);
    }
    if (positions.empty()) return 1;
    Position root = positions.back();
    positions.pop_back();
    for (const Position &p : positions) history.insert(hashOf(p));

    if (perftDepth) {
        std::cout << perft(root, perftDepth) << std::endl;
        return 0;
    }

    std::vector<Move> legal = legalMoves(root);
    if (legal.empty()) {
        std::cout << "none" << std::endl;
        return 0;
    }

    static Net best;
    std::string program = argv[0];
    size_t slash = program.find_last_of("/\\");
    std::string folder = slash == std::string::npos ? "" : program.substr(0, slash + 1);
    if (best.load(folder + "net.bin")) net = &best;

    Result r = think(root, legal, moveTime, 0);
    std::cout << r.move.from << ' ' << r.move.to << ' ' << r.move.promo << ' ' << r.score << ' ' << r.depth << std::endl;
    return 0;
}