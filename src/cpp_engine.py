import os
import subprocess

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine")
PROGRAM = os.path.join(FOLDER, "engine.exe" if os.name == "nt" else "engine_cpp")
MOVE_TIME_MS = 1000


def line(state):
    board, side, castle, ep, halfmove = state
    return " ".join(map(str, [*board, side, castle, ep, halfmove]))


def search(game, time_ms=MOVE_TIME_MS):
    states = [*game.past, game.state()]
    output = subprocess.run(
        ["engine", str(time_ms)],
        executable=PROGRAM,
        cwd=FOLDER,
        input="\n".join(map(line, states)),
        capture_output=True,
        text=True,
        check=True
    ).stdout.split()

    if output[0] == "none":
        return None, 0

    start, end, promo, score, _ = map(int, output)
    return (start, end, promo), score / 100