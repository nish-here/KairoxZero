import math
import os
import random
import shutil
import subprocess
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import cpp_engine
from rules import Game

ENGINE = os.path.join(ROOT, "engine")
BUILDS = {"old": "engine.cpp", "new": "engine_new.cpp"}
PROGRAM = os.path.basename(cpp_engine.PROGRAM)
GAMES, MOVE_TIME_MS, WORKERS = 400, 200, 3


def build(label, source):
    folder = os.path.join(ENGINE, "vs_" + label)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    target = os.path.join("vs_" + label, PROGRAM)
    if shutil.which("g++"):
        command = ["g++", "-O3", "-std=c++17", "-static", source, "-o", target]
    else:
        command = ["cl", "/O2", "/EHsc", "/std:c++17", source, "/Fe:" + target]
    subprocess.run(command, cwd=ENGINE, check=True)


def use(label):
    cpp_engine.FOLDER = os.path.join(ENGINE, "vs_" + label)
    cpp_engine.PROGRAM = os.path.join(cpp_engine.FOLDER, PROGRAM)


def play(number):
    rng = random.Random(number // 2)
    game = Game()
    for _ in range(6):
        game.play(rng.choice(game.legal_moves()))
    new_colour = 1 if number % 2 == 0 else -1

    for _ in range(300):
        outcome = game.result()
        if outcome:
            return (outcome[0] * new_colour + 1) / 2
        use("new" if game.side == new_colour else "old")
        game.play(cpp_engine.search(game, MOVE_TIME_MS)[0])

    return 0.5


def elo(score):
    score = min(max(score, 0.001), 0.999)
    return 400 * math.log10(score / (1 - score))


def report(results):
    count = len(results)
    mean = sum(results) / count
    error = 1.96 * math.sqrt(sum((r - mean) ** 2 for r in results) / count / count)
    print(f"game {count}/{GAMES}: new {sum(results)}/{count}, "
          f"Elo {elo(mean):+.0f} (range {elo(mean - error):+.0f} to {elo(mean + error):+.0f})", flush=True)


if __name__ == "__main__":
    for label, source in BUILDS.items():
        build(label, source)
    results = []
    with Pool(WORKERS) as pool:
        for result in pool.imap_unordered(play, range(GAMES)):
            results.append(result)
            report(results)