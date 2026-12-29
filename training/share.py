import io
import json
import os
import random
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import train as core
from cpp_engine import FOLDER

ROOT = os.path.dirname(FOLDER)
REPO = "nish-here/KairoxZero"
NETS = ["net.bin", "net_train.npz"]
SIZE = (768 * 64 + 128) * 4
SHAPES = [(768, 64), (64,), (64,)]
GAMES, NODES, NEEDED = 400, 5000, 0.55


def call(*command, binary=False):
    result = subprocess.run(command, cwd=ROOT, capture_output=True,
                            text=not binary, encoding=None if binary else "utf-8")
    if result.returncode:
        error = result.stderr.decode(errors="replace") if binary else result.stderr
        raise SystemExit(f"Failed: {' '.join(command)}\n{error}")
    return result.stdout


def valid(files):
    if len(files["net.bin"]) != SIZE or len(files["net_train.npz"]) > 1_000_000:
        return False
    try:
        with np.load(io.BytesIO(files["net_train.npz"]), allow_pickle=False) as saved:
            params = [saved[f"arr_{i}"] for i in range(3)]
        if [p.shape for p in params] != SHAPES or any(p.dtype != np.float32 for p in params):
            return False
        weights = np.frombuffer(files["net.bin"], np.float32)
        return bool(np.isfinite(weights).all()) and all(np.isfinite(p).all() for p in params)
    except Exception:
        return False


def sync():
    call("gh", "release", "download", "--repo", REPO, "--dir", FOLDER,
         "--pattern", "net.bin", "--pattern", "net_train.npz", "--clobber")
    print("You now have the latest network.")


def submit():
    files = {}
    for name in NETS:
        with open(os.path.join(FOLDER, name), "rb") as file:
            files[name] = file.read()
    if not valid(files):
        raise SystemExit("net.bin or net_train.npz is damaged.")

    user = call("gh", "api", "user", "-q", ".login").strip()
    branch = f"nets-{user}-{int(time.time())}"
    folder = f"contributions/{branch}"
    before = call("git", "branch", "--show-current").strip()

    call("gh", "repo", "fork", REPO, "--clone=false")
    call("git", "fetch", f"https://github.com/{REPO}.git", "main")
    call("git", "switch", "-c", branch, "FETCH_HEAD")
    try:
        os.makedirs(os.path.join(ROOT, folder))
        for name in NETS:
            shutil.copyfile(os.path.join(FOLDER, name), os.path.join(ROOT, folder, name))
        call("git", "add", "-f", folder)
        call("git", "-c", f"user.name={user}", "-c", f"user.email={user}@users.noreply.github.com",
             "commit", "-m", f"Networks from {user}", "--", folder)
        call("git", "push", f"https://github.com/{user}/{REPO.split('/')[1]}.git", branch)
        call("gh", "pr", "create", "--repo", REPO, "--head", f"{user}:{branch}", "--base", "main",
             "--title", f"Networks from {user}", "--body", "Trained with self-play.")
    finally:
        call("git", "switch", before)
    print("Sent. Thank you.")


def score():
    workers = max(1, (os.cpu_count() or 2) - 1)
    counts = core.split(GAMES, workers)
    jobs = [["match", n, NODES, random.getrandbits(31), "contrib.bin", "net.bin"] for n in counts]
    with ThreadPoolExecutor(workers) as pool:
        return sum(float(out) for out in pool.map(core.run, jobs)) / sum(counts)


def update():
    pulls = json.loads(call("gh", "pr", "list", "--repo", REPO, "--json", "number,files", "--limit", "50"))
    changed = False
    for pull in sorted(pulls, key=lambda p: p["number"]):
        number = str(pull["number"])
        paths = sorted(f["path"] for f in pull["files"])
        names = [p.rsplit("/", 1)[-1] for p in paths]
        if names != NETS or not all(p.startswith("contributions/") for p in paths):
            print(f"#{number}: skipped, it does not contain only the two network files")
            continue

        call("git", "fetch", f"https://github.com/{REPO}.git", f"pull/{number}/head")
        files = {n: call("git", "show", f"FETCH_HEAD:{p}", binary=True) for n, p in zip(names, paths)}
        if not valid(files):
            print(f"#{number}: skipped, the files are damaged or do not match")
            continue

        with open(os.path.join(FOLDER, "contrib.bin"), "wb") as file:
            file.write(files["net.bin"])
        print(f"#{number}: playing {GAMES} test games...", flush=True)
        result = score()
        better = result >= NEEDED
        if better:
            backup = os.path.join(FOLDER, "backup", time.strftime("%Y%m%d-%H%M%S"))
            os.makedirs(backup)
            for name in NETS:
                current = os.path.join(FOLDER, name)
                if os.path.exists(current):
                    shutil.copy2(current, backup)
                with open(current, "wb") as file:
                    file.write(files[name])
            changed = True
        verdict = f"Scored {result:.1%}. {'Accepted.' if better else 'Not accepted, 55% is needed.'}"
        print(f"#{number}: {verdict}")
        call("gh", "pr", "close", number, "--repo", REPO, "--comment", verdict)

    if changed:
        tag = "nets-" + time.strftime("%Y%m%d-%H%M%S")
        call("gh", "release", "create", tag, *[os.path.join(FOLDER, n) for n in NETS],
             "--repo", REPO, "--title", f"kairoxZero {tag}", "--notes", "Improved network.")
        print(f"Published {tag}.")
    print("Done.")


if __name__ == "__main__":
    {"sync": sync, "submit": submit, "update": update}[sys.argv[1]]()