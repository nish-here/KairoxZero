import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import json
import os
import random
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

import sf_train as sf
import train as core
from cpp_engine import FOLDER, PROGRAM

HISTORY = os.path.join(FOLDER, "train_history.json")
GAMES, TEST_GAMES, NODES, STEPS = 600, 200, 5000, 600
WORKERS = max(1, (os.cpu_count() or 2) - 1)


class Trainer:
    def __init__(self):
        self.history, self.log = [], []
        if os.path.exists(HISTORY):
            with open(HISTORY) as file:
                self.history = json.load(file)
        self.phase, self.done, self.total = "Idle", 0, 1
        self.positions, self.started = 0, time.time()
        self.stop, self.thread = threading.Event(), None
        self.stockfish = False

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def toggle(self):
        if self.running():
            self.stop.set()
            self.say("Stopping after the current games...")
        else:
            self.stop.clear()
            self.thread = threading.Thread(target=self.safe_run)
            self.thread.start()

    def say(self, text):
        self.log = [*self.log, f"{time.strftime('%H:%M:%S')}  {text}"][-6:]

    def safe_run(self):
        try:
            self.run_stockfish() if self.stockfish else self.run()
        except Exception as error:
            self.say(f"Error: {error}")
        self.phase = "Idle"

    def jobs(self, pool, phase, games, build):
        self.phase, self.done, self.total = phase, 0, games
        futures = {pool.submit(core.run, build(random.getrandbits(31))): 2 for _ in range(games // 2)}
        outputs = []
        for future in as_completed(futures):
            if self.stop.is_set():
                pool.shutdown(wait=False, cancel_futures=True)
                return None
            outputs.append(future.result())
            self.done += futures[future]
        return outputs

    def run_stockfish(self, target=1000000):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(root, sf.STOCKFISH)
        if not os.path.exists(path) or not os.path.exists(PROGRAM):
            self.say("Stockfish or engine.exe not found")
            return
        workers = max(1, (os.cpu_count() or 2) // 2)
        data = np.load(sf.DATA) if os.path.exists(sf.DATA) else np.empty((0, 68), np.float32)

        while len(data) < target and not self.stop.is_set():
            self.started, self.positions = time.time(), len(data)
            with ThreadPoolExecutor(workers) as pool:
                outputs = self.jobs(pool, "Making positions", 100,
                                    lambda seed: ["gen", 2, 1000, seed, "net.bin"])
                if outputs is None:
                    break
                fresh = np.array("".join(outputs).split(), np.float32).reshape(-1, 68)
                self.phase, self.done, self.total = "Stockfish is scoring", len(data), target
                parts = [p for p in np.array_split(fresh, workers) if len(p)]
                data = np.concatenate([data, *pool.map(sf.label, [(path, p, 5000) for p in parts])])
            np.save(sf.DATA, data)
            self.say(f"Positions collected: {len(data):,}/{target:,}")
        if self.stop.is_set():
            self.say("Stopped. Positions are saved")
            return

        rng = np.random.default_rng(1)
        params = [(rng.standard_normal((768, 64)) * 0.05).astype(np.float32),
                  np.zeros(64, np.float32), np.zeros(64, np.float32)]
        moments = [(np.zeros_like(p), np.zeros_like(p)) for p in params]
        step, chunk = 0, max(1, len(data) // 512 // 20)
        self.positions, self.started = len(data), time.time()
        self.phase, self.done, self.total = "Learning from Stockfish", 0, 120
        while self.done < self.total and not self.stop.is_set():
            loss, step = core.train(params, moments, data, chunk, step)
            self.done += 1
        if self.stop.is_set():
            self.say("Stopped. Positions are saved")
            return
        np.savez(sf.STATE, *params)
        core.export(params)
        self.say(f"Learning finished, loss {loss:.4f}")

        with ThreadPoolExecutor(workers) as pool:
            outputs = self.jobs(pool, "Testing new network", 400,
                                lambda seed: ["match", 2, 5000, seed, "net_new.bin", "net.bin"])
        if outputs is None:
            return
        score = sum(map(float, outputs))
        if score >= 212:
            shutil.copyfile(core.CANDIDATE, core.BEST)
        self.say(f"Test {score}/400: {'network switched ON' if score >= 212 else 'not better, unchanged'}")

    def run(self):
        if not os.path.exists(PROGRAM):
            self.say("Run build.bat first")
            return
        rng = np.random.default_rng()
        params = [(rng.standard_normal((768, 64)) * 0.05).astype(np.float32),
                  np.zeros(64, np.float32), np.zeros(64, np.float32)]
        if os.path.exists(core.STATE):
            with np.load(core.STATE) as saved:
                params = [saved[f"arr_{i}"] for i in range(3)]
        moments = [(np.zeros_like(p), np.zeros_like(p)) for p in params]
        data, step = np.empty((0, 68), np.float32), 0
        self.say(f"Training with {WORKERS} workers")

        while not self.stop.is_set():
            self.started = time.time()
            with ThreadPoolExecutor(WORKERS) as pool:
                outputs = self.jobs(pool, "Playing games", GAMES,
                                    lambda seed: ["gen", 2, NODES, seed, "net.bin"])
            if outputs is None:
                break
            fresh = np.array("".join(outputs).split(), np.float32).reshape(-1, 68)
            data = np.concatenate([data, fresh])[-600000:]
            self.positions = len(data)

            self.phase, self.done, self.total = "Learning", 0, STEPS
            for _ in range(STEPS // 20):
                loss, step = core.train(params, moments, data, 20, step)
                self.done += 20
                if self.stop.is_set():
                    break
            np.savez(core.STATE, *params)
            core.export(params)

            with ThreadPoolExecutor(WORKERS) as pool:
                outputs = self.jobs(pool, "Testing new network", TEST_GAMES,
                                    lambda seed: ["match", 2, NODES, seed, "net_new.bin", "net.bin"])
            if outputs is None:
                break
            score = sum(map(float, outputs))
            kept = score / TEST_GAMES >= 0.55
            if kept:
                shutil.copyfile(core.CANDIDATE, core.BEST)
            seconds = time.time() - self.started
            self.history.append({"loss": loss, "score": score, "kept": kept,
                                 "seconds": seconds, "positions": len(fresh)})
            with open(HISTORY, "w") as file:
                json.dump(self.history, file)
            self.say(f"Iteration {len(self.history)}: {score}/{TEST_GAMES} {'KEPT' if kept else 'not kept'}")
        self.say("Stopped")


def main():
    import pygame

    pygame.init()
    screen = pygame.display.set_mode((900, 640))
    pygame.display.set_caption("ChessIQ training")
    clock = pygame.time.Clock()
    big = pygame.font.SysFont("Arial", 28, bold=True)
    font = pygame.font.SysFont("Arial", 16, bold=True)
    trainer, button = Trainer(), pygame.Rect(740, 20, 140, 44)
    switch = pygame.Rect(530, 20, 195, 44)
    grey, green, white = (150, 150, 160), (110, 180, 90), (235, 235, 235)

    def write(text, pos, colour=white, face=font):
        screen.blit(face.render(str(text), True, colour), pos)

    def panel(x, y, w, h, title=""):
        pygame.draw.rect(screen, (48, 48, 54), (x, y, w, h), border_radius=8)
        write(title, (x + 12, y + 8), grey)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and button.collidepoint(event.pos):
                trainer.toggle()
            elif (event.type == pygame.MOUSEBUTTONDOWN and switch.collidepoint(event.pos)
                  and not trainer.running()):
                trainer.stockfish = not trainer.stockfish

        screen.fill((32, 32, 36))
        history = trainer.history
        write("ChessIQ Training", (20, 24), face=big)
        pygame.draw.rect(screen, (170, 70, 60) if trainer.running() else (80, 140, 70), button, border_radius=8)
        write("Stop" if trainer.running() else "Start", (788, 33))

        pygame.draw.rect(screen, (65, 65, 70), switch, border_radius=8)
        write("Mode: Stockfish" if trainer.stockfish else "Mode: Self-play", (562, 33))

        elapsed = int(time.time() - trainer.started) if trainer.running() else 0
        panel(20, 80, 860, 90)
        write(f"{trainer.phase}   {trainer.done}/{trainer.total}" if trainer.running() else "Idle", (32, 90))
        write(f"This iteration: {elapsed // 60}m {elapsed % 60}s", (680, 90), grey)
        pygame.draw.rect(screen, (70, 70, 78), (32, 125, 836, 24), border_radius=6)
        if trainer.running():
            pygame.draw.rect(screen, green, (32, 125, 836 * trainer.done // trainer.total, 24), border_radius=6)

        average = sum(h["seconds"] for h in history[-5:]) / max(1, len(history[-5:]))
        cards = [("Iterations", len(history)), ("Networks kept", sum(h["kept"] for h in history)),
                 ("Last loss", f"{history[-1]['loss']:.4f}" if history else "-"),
                 ("Avg iteration", f"{average:.0f}s" if history else "-"),
                 ("Positions stored", f"{trainer.positions:,}")]
        for i, (title, value) in enumerate(cards):
            panel(20 + i * 173, 180, 168, 76, title)
            write(value, (32 + i * 173, 210), face=big)

        recent = history[-40:]
        panel(20, 266, 425, 220, "Loss (last 40)")
        if len(recent) > 1:
            values = [h["loss"] for h in recent]
            low, high = min(values), max(values)
            points = [(36 + i * 390 / (len(values) - 1), 460 - (v - low) / (high - low or 1) * 150)
                      for i, v in enumerate(values)]
            pygame.draw.lines(screen, (90, 160, 230), False, points, 3)
            write(f"{high:.3f}", (370, 274), grey)
            write(f"{low:.3f}", (370, 464), grey)

        panel(455, 266, 425, 220, "Test score %  (line = 55% needed)")
        for i, h in enumerate(recent):
            percent = h["score"] / TEST_GAMES
            height = int(max(0, min(1, (percent - 0.35) / 0.35)) * 170)
            pygame.draw.rect(screen, green if h["kept"] else grey, (467 + i * 10, 476 - height, 7, height))
        line = 476 - int((0.55 - 0.35) / 0.35 * 170)
        pygame.draw.line(screen, (230, 180, 80), (465, line), (870, line), 1)

        panel(20, 496, 860, 130, "Log")
        for i, text in enumerate(trainer.log):
            write(text, (32, 518 + i * 17))

        pygame.display.flip()
        clock.tick(30)

    trainer.stop.set()
    pygame.quit()


if __name__ == "__main__":
    main()