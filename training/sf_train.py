import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import argparse
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import train as core
from cpp_engine import FOLDER

DATA = os.path.join(FOLDER, "sf_data.npy")
STATE = os.path.join(FOLDER, "sf_net.npz")
STOCKFISH = os.path.join("opponents", "stockfish", "stockfish-windows-x86-64-universal.exe")


def fen(row):
    rows = []
    for r in range(8):
        text, empty = "", 0
        for piece in row[r * 8:r * 8 + 8].astype(int):
            if not piece:
                empty += 1
                continue
            letter = "PNBRQK"[abs(piece) - 1]
            text += (str(empty) if empty else "") + (letter if piece > 0 else letter.lower())
            empty = 0
        rows.append(text + (str(empty) if empty else ""))
    return f"{'/'.join(rows)} {'w' if row[64] > 0 else 'b'} - - 0 1"


def label(args):
    path, rows, nodes = args
    process = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for row in rows:
        process.stdin.write(f"position fen {fen(row)}\ngo nodes {nodes}\n")
        process.stdin.flush()
        score = 0
        while True:
            words = process.stdout.readline().split()
            if not words:
                raise RuntimeError("Stockfish stopped unexpectedly")
            if words[0] == "bestmove":
                break
            if "score" in words:
                i = words.index("score")
                value = int(words[i + 2])
                score = value if words[i + 1] == "cp" else (3000 if value > 0 else -3000)
        row[66] = score
        row[67] = core.sigmoid(score / 100)
    process.stdin.write("quit\n")
    process.stdin.flush()
    process.wait()
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--positions", type=int, default=1000000)
    parser.add_argument("--stockfish", default=STOCKFISH)
    parser.add_argument("--nodes", type=int, default=5000)
    parser.add_argument("--games", type=int, default=600)
    parser.add_argument("--test-games", type=int, default=400)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = parser.parse_args()
    path = os.path.abspath(args.stockfish)
    if not os.path.exists(path):
        raise SystemExit("Stockfish not found. Pass it with --stockfish")

    data = np.load(DATA) if os.path.exists(DATA) else np.empty((0, 68), np.float32)
    with ThreadPoolExecutor(args.workers) as pool:
        while len(data) < args.positions:
            start = time.time()
            fresh = core.generate(pool, args.games, 1000, args.workers)
            parts = np.array_split(fresh, args.workers)
            jobs = [(path, part, args.nodes) for part in parts if len(part)]
            data = np.concatenate([data, *pool.map(label, jobs)])
            np.save(DATA, data)
            print(f"{len(data):,}/{args.positions:,} positions ({time.time() - start:.0f}s)", flush=True)

        print("Learning...", flush=True)
        rng = np.random.default_rng(1)
        params = [(rng.standard_normal((768, 64)) * 0.05).astype(np.float32),
                  np.zeros(64, np.float32), np.zeros(64, np.float32)]
        moments = [(np.zeros_like(p), np.zeros_like(p)) for p in params]
        step = 0
        for epoch in range(args.epochs):
            loss, step = core.train(params, moments, data, len(data) // 512, step)
            print(f"epoch {epoch + 1}/{args.epochs}: loss {loss:.4f}", flush=True)
        np.savez(STATE, *params)
        core.export(params)

        print("Testing against the current engine...", flush=True)
        score, games = core.match(pool, args.test_games, 5000, args.workers)
    if score / games >= 0.53:
        os.replace(core.CANDIDATE, core.BEST)
        print(f"{score}/{games}: better. The network is now ON (engine/net.bin).")
    else:
        print(f"{score}/{games}: not clearly better. Your engine is unchanged.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. Labelled positions are saved.")