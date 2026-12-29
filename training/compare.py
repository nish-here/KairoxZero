import os, shutil, sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import cpp_engine
import match

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, "engine")
STOCKFISH = os.path.join(ROOT, "opponents", "stockfish", "stockfish-windows-x86-64-universal.exe")
SETUPS = {"selfplay": "net.bin", "nonet": None, "stockfishnet": "net_new.bin"}
GAMES, ELO = 30, 2000


def prepare(label, net):
    folder = os.path.join(ENGINE, "test_" + label)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    program = os.path.basename(cpp_engine.PROGRAM)
    shutil.copy2(os.path.join(ENGINE, program), folder)
    if net:
        shutil.copy2(os.path.join(ENGINE, net), os.path.join(folder, "net.bin"))


def resumed(label):
    for arg in sys.argv[1:]:
        if arg.startswith(label + "="):
            done, total = arg.split("=")[1].split(":")
            return int(done), float(total)
    return 0, 0.0


def run(label):
    cpp_engine.FOLDER = os.path.join(ENGINE, "test_" + label)
    cpp_engine.PROGRAM = os.path.join(cpp_engine.FOLDER, os.path.basename(cpp_engine.PROGRAM))
    os.chdir(ROOT)
    options = [("UCI_LimitStrength", "true"), ("UCI_Elo", ELO)]
    opponent = match.Opponent([STOCKFISH], "movetime 1000", options)
    viewer = match.Viewer() if "--watch" in sys.argv else None
    start, total = resumed(label)
    for game in range(start, GAMES):
        colour = 1 if game % 2 == 0 else -1
        opening = match.OPENINGS[(game // 2) % len(match.OPENINGS)].split()
        title = f"{label}: game {game + 1}, engine is {'White' if colour == 1 else 'Black'}"
        total += match.play(opponent, colour, opening, viewer, title)
        print(f"{label}: game {game + 1}, score {total}/{game + 1}", flush=True)
    opponent.send("quit")
    return label, total


if __name__ == "__main__":
    os.chdir(ROOT)
    for label, net in SETUPS.items():
        prepare(label, net)
    with Pool(len(SETUPS)) as pool:
        results = pool.map(run, SETUPS)
    print("\nFinal results")
    for label, total in results:
        print(f"{label}: {total}/{GAMES}")