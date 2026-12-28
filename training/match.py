import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import argparse
import math
import os
import subprocess

import cpp_engine
from cpp_engine import search
from rules import Game, name

OPENINGS = [
    "e2e4 e7e5 g1f3 b8c6",
    "d2d4 d7d5 c2c4 e7e6",
    "e2e4 c7c5 g1f3 d7d6",
    "d2d4 g8f6 c2c4 e7e6",
    "c2c4 e7e5 b1c3 g8f6"
]


class Viewer:
    def __init__(self):
        import pygame

        self.pygame = pygame
        self.closed = False
        pygame.init()
        self.screen = pygame.display.set_mode((640, 640))
        self.images = {}

        for sign, colour in ((1, "w"), (-1, "b")):
            for code, letter in enumerate("PNBRQK", 1):
                image = pygame.image.load(f"assets/images/{colour}{letter}.png").convert_alpha()
                self.images[sign * code] = pygame.transform.smoothscale(image, (80, 80))

    def show(self, pos, title):
        pygame = self.pygame
        if self.closed:
            return

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.closed = True
                pygame.quit()
                return

        pygame.display.set_caption(title)

        for square, piece in enumerate(pos.board):
            row, col = divmod(square, 8)
            shade = (240, 217, 181) if (row + col) % 2 == 0 else (181, 136, 99)
            pygame.draw.rect(self.screen, shade, (col * 80, row * 80, 80, 80))
            if piece:
                self.screen.blit(self.images[piece], (col * 80, row * 80))

        pygame.display.flip()
        pygame.time.wait(600)


class Opponent:
    def __init__(self, command, limit, options=()):
        self.limit = limit
        self.process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1
        )
        self.send("uci")
        self.wait("uciok")
        for option, value in options:
            self.send(f"setoption name {option} value {value}")
        self.send("isready")
        self.wait("readyok")

    def send(self, line):
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    def wait(self, word):
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("The opponent engine closed. Check the file paths.")
            if line.startswith(word):
                return line.split()

    def move(self, history):
        self.send("position startpos moves " + " ".join(history))
        self.send(f"go {self.limit}")
        return self.wait("bestmove")[1]


def play(opponent, colour, opening, viewer=None, title=""):
    game = Game()
    opponent.send("ucinewgame")

    for ply in range(300):
        if viewer:
            viewer.show(game, title)
        outcome = game.result()
        if outcome:
            return (outcome[0] * colour + 1) / 2

        legal = {name(m): m for m in game.legal_moves()}
        if ply < len(opening):
            move = legal[opening[ply]]
        elif game.side == colour:
            move = search(game)[0]
        else:
            move = legal[opponent.move(game.names)]
        game.play(move)

    return 0.5


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lc0", default="lc0/lc0.exe")
    parser.add_argument("--weights", default="lc0/maia-1100.pb.gz")
    parser.add_argument("--rating", type=int, default=1100)
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--stockfish", help="path to stockfish.exe")
    parser.add_argument("--elo", type=int, default=2000)
    parser.add_argument("--engine", help="another build of your engine to test")
    args = parser.parse_args()
    if args.engine:
        cpp_engine.PROGRAM = os.path.abspath(args.engine)

    if args.stockfish:
        options = [("UCI_LimitStrength", "true"), ("UCI_Elo", args.elo)]
        opponent = Opponent([args.stockfish], "movetime 1000", options)
        args.rating = args.elo
    else:
        opponent = Opponent([args.lc0, f"--weights={args.weights}"], "nodes 1")
    total = 0.0
    viewer = Viewer() if args.watch else None

    for game in range(args.games):
        colour = 1 if game % 2 == 0 else -1
        opening = OPENINGS[(game // 2) % len(OPENINGS)].split()
        title = f"Game {game + 1}: your engine is {'White' if colour == 1 else 'Black'}"
        result = play(opponent, colour, opening, viewer, title)
        total += result
        label = {1.0: "win", 0.5: "draw", 0.0: "loss"}[result]
        side = "White" if colour == 1 else "Black"
        print(f"game {game + 1} as {side}: {label}  (score {total}/{game + 1})", flush=True)

    opponent.send("quit")

    if 0 < total < args.games:
        rating = args.rating + 400 * math.log10(total / (args.games - total))
        print(f"Estimated rating: about {rating:.0f}")
    else:
        side = "above" if total else "below"
        print(f"Every game went one way: your engine is probably well {side} this opponent.")


if __name__ == "__main__":
    main()