import re

from rules import Game, name


def san(game, move):
    start, end, promo = move
    piece = abs(game.board[start])
    capture = game.board[end] != 0 or (piece == 1 and end == game.ep)
    square = name((start, end, 0))[2:]
    if piece == 6 and abs(end - start) == 2:
        text = "O-O" if end > start else "O-O-O"
    elif piece == 1:
        text = ("abcdefgh"[start % 8] + "x" if capture else "") + square
        if promo:
            text += "=" + "  NBRQ"[promo]
    else:
        rivals = [s for s, e, _ in game.legal_moves()
                  if e == end and s != start and game.board[s] == game.board[start]]
        origin = name((start, end, 0))[:2]
        extra = ""
        if rivals:
            if all(s % 8 != start % 8 for s in rivals):
                extra = origin[0]
            elif all(s // 8 != start // 8 for s in rivals):
                extra = origin[1]
            else:
                extra = origin
        text = "  NBRQK"[piece] + extra + ("x" if capture else "") + square
    state = game.state()
    game.apply(move)
    if game.in_check():
        text += "+" if game.legal_moves() else "#"
    game.restore(state)
    return text


def write(moves, result):
    words = [f"{i // 2 + 1}. {m}" if i % 2 == 0 else m for i, m in enumerate(moves)]
    return f'[Event "KairoxZero game"]\n[Result "{result}"]\n\n{" ".join(words + [result])}\n'


def read(text):
    if '[FEN ' in text:
        raise ValueError("Games from a custom position aren't supported")
    body = re.sub(r"\[[^\]]*\]|\{[^}]*\}|;[^\n]*|\$\d+", " ", text)
    while "(" in body:
        body, count = re.subn(r"\([^()]*\)", " ", body)
        if not count:
            break
    game, moves = Game(), []
    for word in body.split():
        word = re.sub(r"^\d+\.+", "", word).rstrip("+#!?").replace("0-0-0", "O-O-O").replace("0-0", "O-O")
        if not word or word in ("1-0", "0-1", "1/2-1/2", "*"):
            continue
        for move in game.legal_moves():
            if san(game, move).rstrip("+#") == word:
                moves.append(move)
                game.play(move)
                break
        else:
            raise ValueError(f"Can't read the move {word}")
    return moves