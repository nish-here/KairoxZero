PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 1, 2, 3, 4, 5, 6
STRAIGHT = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIAGONAL = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
JUMPS = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]
RIGHTS_MASK = {60: 12, 63: 14, 56: 13, 4: 3, 7: 11, 0: 7}


def name(move):
    start, end, promo = move
    text = "".join("abcdefgh"[s % 8] + str(8 - s // 8) for s in (start, end))
    return text + ("  nbrq"[promo].strip() if promo else "")


def step(square, dr, dc):
    row, col = square // 8 + dr, square % 8 + dc
    return row * 8 + col if 0 <= row < 8 and 0 <= col < 8 else None


class Game:
    def __init__(self):
        back = [ROOK, KNIGHT, BISHOP, QUEEN, KING, BISHOP, KNIGHT, ROOK]
        self.board = [-p for p in back] + [-PAWN] * 8 + [0] * 32 + [PAWN] * 8 + back
        self.side, self.castle, self.ep, self.halfmove = 1, 15, -1, 0
        self.past, self.names = [], []

    def state(self):
        return tuple(self.board), self.side, self.castle, self.ep, self.halfmove

    def restore(self, state):
        board, self.side, self.castle, self.ep, self.halfmove = state
        self.board = list(board)

    def attacked(self, square, by):
        for dc in (-1, 1):
            source = step(square, by, dc)
            if source is not None and self.board[source] == by * PAWN:
                return True
        for offsets, kind in ((JUMPS, KNIGHT), (STRAIGHT + DIAGONAL, KING)):
            for offset in offsets:
                source = step(square, *offset)
                if source is not None and self.board[source] == by * kind:
                    return True
        for directions, kind in ((STRAIGHT, ROOK), (DIAGONAL, BISHOP)):
            for direction in directions:
                source = step(square, *direction)
                while source is not None:
                    piece = self.board[source]
                    if piece:
                        if piece in (by * kind, by * QUEEN):
                            return True
                        break
                    source = step(source, *direction)
        return False

    def in_check(self, side=None):
        side = side or self.side
        return self.attacked(self.board.index(side * KING), -side)

    def pseudo_moves(self):
        board, side = self.board, self.side
        for start in range(64):
            piece = board[start] * side
            if piece <= 0:
                continue
            if piece == PAWN:
                targets = []
                one = step(start, -side, 0)
                if one is not None and not board[one]:
                    targets.append(one)
                    if start // 8 == (6 if side == 1 else 1) and not board[one - 8 * side]:
                        targets.append(one - 8 * side)
                for dc in (-1, 1):
                    end = step(start, -side, dc)
                    if end is not None and (board[end] * side < 0 or end == self.ep):
                        targets.append(end)
                for end in targets:
                    if end // 8 in (0, 7):
                        for promo in (QUEEN, KNIGHT, ROOK, BISHOP):
                            yield start, end, promo
                    else:
                        yield start, end, 0
            elif piece in (KNIGHT, KING):
                for offset in JUMPS if piece == KNIGHT else STRAIGHT + DIAGONAL:
                    end = step(start, *offset)
                    if end is not None and board[end] * side <= 0:
                        yield start, end, 0
            else:
                directions = {BISHOP: DIAGONAL, ROOK: STRAIGHT, QUEEN: STRAIGHT + DIAGONAL}[piece]
                for direction in directions:
                    end = step(start, *direction)
                    while end is not None:
                        if board[end] * side <= 0:
                            yield start, end, 0
                        if board[end]:
                            break
                        end = step(end, *direction)

        home, bit = (60, 1) if side == 1 else (4, 4)
        if board[home] != side * KING or not self.castle & (bit * 3) or self.attacked(home, -side):
            return
        for right, direction, empty in ((bit, 1, (1, 2)), (bit * 2, -1, (-1, -2, -3))):
            rook = home + (3 if direction == 1 else -4)
            if (self.castle & right and board[rook] == side * ROOK
                    and not any(board[home + offset] for offset in empty)
                    and not self.attacked(home + direction, -side)
                    and not self.attacked(home + 2 * direction, -side)):
                yield home, home + 2 * direction, 0

    def apply(self, move):
        start, end, promo = move
        board, side = self.board, self.side
        piece, captured = board[start], board[end] != 0
        kind = abs(piece)
        board[end] = side * promo if promo else piece
        board[start] = 0
        ep = -1
        if kind == PAWN:
            if end == self.ep:
                board[end + 8 * side] = 0
                captured = True
            elif abs(start - end) == 16:
                if any(s is not None and board[s] == -side * PAWN
                       for s in (step(end, 0, -1), step(end, 0, 1))):
                    ep = (start + end) // 2
        if kind == KING and abs(start - end) == 2:
            rook_from, rook_to = (start + 3, start + 1) if end > start else (start - 4, start - 1)
            board[rook_to], board[rook_from] = board[rook_from], 0
        self.castle &= RIGHTS_MASK.get(start, 15) & RIGHTS_MASK.get(end, 15)
        self.halfmove = 0 if kind == PAWN or captured else self.halfmove + 1
        self.ep, self.side = ep, -side
        return captured

    def legal_moves(self):
        state, side, legal = self.state(), self.side, []
        for move in list(self.pseudo_moves()):
            self.apply(move)
            if not self.in_check(side):
                legal.append(move)
            self.restore(state)
        return legal

    def play(self, move):
        self.past.append(self.state())
        self.names.append(name(move))
        return self.apply(move)

    def undo(self):
        if self.past:
            self.restore(self.past.pop())
            self.names.pop()

    def insufficient(self):
        rest = [(abs(p), (s // 8 + s % 8) % 2) for s, p in enumerate(self.board) if p and abs(p) != KING]
        if not rest or (len(rest) == 1 and rest[0][0] in (KNIGHT, BISHOP)):
            return True
        return all(kind == BISHOP for kind, _ in rest) and len({shade for _, shade in rest}) == 1

    def result(self):
        if not self.legal_moves():
            if self.in_check():
                winner = -self.side
                return winner, f"Checkmate! {'White' if winner == 1 else 'Black'} wins!"
            return 0, "Draw by stalemate!"
        if self.insufficient():
            return 0, "Draw: insufficient material!"
        if self.halfmove >= 100:
            return 0, "Draw by 50-move rule!"
        key = self.state()[:4]
        if sum(state[:4] == key for state in self.past) >= 2:
            return 0, "Draw by repetition!"
        return None