import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import argparse
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from cpp_engine import FOLDER, PROGRAM

BEST = os.path.join(FOLDER, "net.bin")
CANDIDATE = os.path.join(FOLDER, "net_new.bin")
STATE = os.path.join(FOLDER, "net_train.npz")
FLIP = np.arange(64) ^ 56
CODES = [1, 2, 3, 4, 5, 6, -1, -2, -3, -4, -5, -6]


def run(args):
    return subprocess.run(
        [PROGRAM, *map(str, args)], cwd=FOLDER, capture_output=True, text=True, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).stdout


def split(total, parts):
    return [n for n in (2 * ((total // 2 + i) // parts) for i in range(parts)) if n]


def generate(pool, games, nodes, workers):
    jobs = [
        ["gen", n, nodes, random.getrandbits(31), "net.bin"]
        for n in split(games, workers)
    ]
    text = "".join(pool.map(run, jobs))
    return np.array(text.split(), dtype=np.float32).reshape(-1, 68)


def match(pool, games, nodes, workers):
    counts = split(games, workers)
    jobs = [
        ["match", n, nodes, random.getrandbits(31), "net_new.bin", "net.bin"]
        for n in counts
    ]
    return sum(float(out) for out in pool.map(run, jobs)), sum(counts)


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x / 2, -30, 30)))


def train(params, moments, data, steps, step):
    for _ in range(steps):
        batch = data[np.random.randint(len(data), size=512)]
        boards, side = batch[:, :64], batch[:, 64]
        boards = np.where(side[:, None] > 0, boards, -boards[:, FLIP])
        x = np.concatenate([boards == c for c in CODES], axis=1).astype(np.float32)
        static, search, result = batch[:, 65] / 100, batch[:, 66] / 100, batch[:, 67]
        target = 0.8 * sigmoid(search) + 0.2 * result

        w1, b1, w2 = params
        raw = x @ w1 + b1
        hidden = np.clip(raw, 0, 1)
        correction = np.tanh(hidden @ w2)
        prediction = sigmoid(static + 0.5 * correction)

        d_out = (prediction - target) * 0.5 * (1 - correction ** 2) / (2 * len(x))
        d_hidden = np.outer(d_out, w2) * ((raw > 0) & (raw < 1))
        grads = [x.T @ d_hidden, d_hidden.sum(axis=0), hidden.T @ d_out]

        step += 1
        for p, g, (m, v) in zip(params, grads, moments):
            m += 0.1 * (g - m)
            v += 0.001 * (g * g - v)
            p -= 0.001 * (m / (1 - 0.9 ** step)) / (np.sqrt(v / (1 - 0.999 ** step)) + 1e-8)

    p = np.clip(prediction, 1e-7, 1 - 1e-7)
    loss = -np.mean(target * np.log(p) + (1 - target) * np.log(1 - p))
    return float(loss), step


def export(params):
    np.concatenate([p.ravel() for p in params]).astype(np.float32).tofile(CANDIDATE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--games", type=int, default=600)
    parser.add_argument("--test-games", type=int, default=200)
    parser.add_argument("--nodes", type=int, default=5000)
    parser.add_argument("--steps", type=int, default=600)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args()

    if not os.path.exists(PROGRAM):
        raise SystemExit("Build the engine first: .\\build.bat")

    rng = np.random.default_rng()
    params = [
        (rng.standard_normal((768, 64)) * 0.05).astype(np.float32),
        np.zeros(64, dtype=np.float32),
        np.zeros(64, dtype=np.float32)
    ]
    if os.path.exists(STATE):
        with np.load(STATE) as saved:
            params = [saved[f"arr_{i}"] for i in range(3)]

    moments = [(np.zeros_like(p), np.zeros_like(p)) for p in params]
    data = np.empty((0, 68), dtype=np.float32)
    step = 0

    print(f"Training with {args.workers} workers. Press Ctrl+C to stop.", flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        for iteration in range(1, args.iterations + 1):
            start = time.time()
            fresh = generate(pool, args.games, args.nodes, args.workers)
            data = np.concatenate([data, fresh])[-600000:]
            loss, step = train(params, moments, data, args.steps, step)
            np.savez(STATE, *params)
            export(params)

            points, games = match(pool, args.test_games, args.nodes, args.workers)
            better = points / games >= 0.55
            if better:
                shutil.copyfile(CANDIDATE, BEST)

            print(
                f"iter {iteration}: {len(fresh)} positions, loss {loss:.4f}, "
                f"test {points}/{games} {'KEPT' if better else 'not kept'}, "
                f"time {time.time() - start:.0f}s",
                flush=True
            )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")