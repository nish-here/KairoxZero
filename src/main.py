import math
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor
from tkinter import Tk, filedialog

import pygame

import pgn
from cpp_engine import search
from rules import Game, name

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(HERE, "assets")
LEVELS = {"Easy": 100, "Medium": 500, "Hard": 1500}
CLOCKS = {"No clock": None, "3+2": (180, 2), "10+0": (600, 0)}
MODES = {"Play White": {-1}, "Play Black": {1}, "2 players": set(), "Watch engine": {1, -1}}

OPENINGS = [line.split() for line in (
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6", "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7",
    "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4", "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6",
    "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 g7g6", "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5",
    "e2e4 e7e6 d2d4 d7d5 e4e5 c7c5", "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7",
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6", "c2c4 e7e5 b1c3 g8f6 g2g3 d7d5",
    "d2d4 d7d5 c1f4 g8f6 e2e3 e7e6 g1f3")]

pygame.init()
screen = pygame.display.set_mode((1000, 640))
pygame.display.set_caption("KairoxZero")
clock = pygame.time.Clock()
big = pygame.font.SysFont("Arial", 30, bold=True)
font = pygame.font.SysFont("Arial", 17, bold=True)
small = pygame.font.SysFont("Arial", 13, bold=True)
sounds = {k: pygame.mixer.Sound(p) for k in ("move", "capture", "check", "castle", "promote", "checkmate")
          if os.path.exists(p := os.path.join(ASSETS, "sounds", k + ".wav"))}
images, icons = {}, {}
for sign, colour in ((1, "w"), (-1, "b")):
    for code, letter in enumerate("PNBRQK", 1):
        picture = pygame.image.load(os.path.join(ASSETS, "images", colour + letter + ".png")).convert_alpha()
        images[sign * code] = pygame.transform.smoothscale(picture, (80, 80))
        icons[sign * code] = pygame.transform.smoothscale(picture, (24, 24))


def write(text, pos, colour=(235, 235, 235), face=font, centre=False):
    surface = face.render(text, True, colour)
    screen.blit(surface, surface.get_rect(**{"center" if centre else "topleft": pos}))


def button(rect, text, active=False):
    hover = rect.collidepoint(pygame.mouse.get_pos())
    colour = (110, 150, 80) if active else (90, 90, 95) if hover else (65, 65, 70)
    pygame.draw.rect(screen, colour, rect, border_radius=6)
    write(text, rect.center, centre=True)


def dialog(save):
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    ask = filedialog.asksaveasfilename if save else filedialog.askopenfilename
    path = ask(filetypes=[("PGN", "*.pgn")], defaultextension=".pgn", initialdir=HERE)
    root.destroy()
    return path


class App:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.mode, self.level, self.control = "Play White", "Medium", "No clock"
        self.screen_name, self.job = "menu", None
        self.new_game()

    def new_game(self):
        self.game, self.sans, self.evals = Game(), [], {}
        self.ai = set(MODES[self.mode])
        self.flipped = self.ai == {1}
        limit = CLOCKS[self.control]
        self.times = {1: limit[0], -1: limit[0]} if limit else None
        self.time_log, self.job, self.message = [], None, ""
        self.review, self.view = False, 0
        self.tick = time.time()
        self.refresh()

    def refresh(self):
        self.selected, self.promotion, self.drag = None, [], False
        self.hint, self.want_hint, self.anim = None, False, None
        self.result = self.game.result()
        self.legal = [] if self.result else self.game.legal_moves()
        self.view = len(self.sans)

    def states(self):
        return [*self.game.past, self.game.state()]

    def live(self):
        return self.view == len(self.sans)

    def position(self, ply):
        states = self.states()
        game = Game()
        game.restore(states[ply])
        game.past = states[:ply]
        return game

    def play(self, move, animate=True):
        piece = self.game.board[move[0]]
        self.sans.append(pgn.san(self.game, move))
        if self.times:
            self.time_log.append(dict(self.times))
            self.times[self.game.side] += CLOCKS[self.control][1]
        castled = abs(piece) == 6 and abs(move[1] - move[0]) == 2
        captured = self.game.play(move)
        self.refresh()
        if animate:
            self.anim = [(move[0], move[1])], time.time()
            if castled:
                right = move[1] > move[0]
                self.anim[0].append((move[0] + (3 if right else -4), move[0] + (1 if right else -1)))
        kind = "check" if self.game.in_check() and "check" in sounds else "capture" if captured else "castle" if castled and "castle" in sounds else "move"
        if move[2] and "promote" in sounds:
            kind = "promote"
        if self.result and self.result[0] and "checkmate" in sounds:
            kind = "checkmate"
        if kind in sounds:
            sounds[kind].play()

    def undo(self):
        if not self.sans:
            return
        humans = {1, -1} - self.ai
        for _ in range(2):
            self.evals.pop(len(self.sans), None)
            self.game.undo()
            self.sans.pop()
            if self.time_log:
                self.times = self.time_log.pop()
            if not self.sans or not humans or self.game.side in humans:
                break
        self.review, self.message = False, ""
        self.refresh()

    def command(self, label):
        if label == "Undo":
            self.undo()
        elif label == "New":
            self.new_game()
        elif label == "Flip":
            self.flipped = not self.flipped
        elif label == "Menu":
            self.screen_name = "menu"
        elif label == "Hint" and not self.result and self.live() and self.game.side not in self.ai:
            self.want_hint = True
        elif label == "Resign" and not self.result and self.sans:
            humans = {1, -1} - self.ai
            loser = humans.pop() if len(humans) == 1 else self.game.side
            self.finish(-loser, "resigns")
        elif label == "Review" and self.sans:
            self.review, self.view = True, 0
            self.ai = set()
        elif label == "Save":
            path = dialog(True)
            if path:
                score = {1: "1-0", -1: "0-1", 0: "1/2-1/2"}[self.result[0]] if self.result else "*"
                with open(path, "w", encoding="utf-8") as file:
                    file.write(pgn.write(self.sans, score))
        elif label == "Load":
            path = dialog(False)
            if path:
                self.load(path)

    def load(self, path):
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as file:
                moves = pgn.read(file.read())
        except (OSError, ValueError) as error:
            self.message = str(error)
            return
        self.new_game()
        self.ai, self.times = set(), None
        for move in moves:
            self.play(move, False)
        self.review, self.view = True, 0

    def finish(self, winner, reason):
        loser = "White" if winner == -1 else "Black"
        self.result = winner, f"{loser} {reason}"
        self.legal, self.promotion, self.selected = [], [], None

    def square_at(self, x, y):
        square = y // 80 * 8 + x // 80
        return 63 - square if self.flipped else square

    def corner(self, square):
        row, col = divmod(63 - square if self.flipped else square, 8)
        return col * 80, row * 80

    def picker(self, index):
        x, y = self.corner(self.promotion[0][1])
        return pygame.Rect(x, y + index * (80 if y == 0 else -80), 80, 80)

    def mouse_down(self, x, y):
        if self.screen_name == "menu":
            for rect, group, value in self.menu_buttons():
                if rect.collidepoint(x, y):
                    if group == "start":
                        self.screen_name = "game"
                        self.new_game()
                    else:
                        setattr(self, group, value)
            return
        if self.promotion:
            picked = [m for i, m in enumerate(self.promotion) if self.picker(i).collidepoint(x, y)]
            if picked:
                self.play(picked[0])
            else:
                self.promotion, self.selected = [], None
            return
        for rect, label in self.buttons():
            if rect.collidepoint(x, y):
                self.command(label)
                return
        if x >= 680 and 150 <= y < 430:
            ply = self.first_row() * 2 + (y - 150) // 20 * 2 + (1 if x < 840 else 2)
            if ply <= len(self.sans):
                self.view = ply
        elif x < 640 and self.live() and not self.result and self.game.side not in self.ai:
            square = self.square_at(x, y)
            if self.game.board[square] * self.game.side > 0:
                self.selected, self.drag = square, True
            else:
                self.move_to(square, True)

    def move_to(self, square, animate):
        moves = [m for m in self.legal if m[:2] == (self.selected, square)]
        if len(moves) > 1:
            self.promotion = moves
        elif moves:
            self.play(moves[0], animate)
        else:
            self.selected = None

    def mouse_up(self, x, y):
        if self.drag:
            self.drag = False
            if x < 640 and self.square_at(x, y) != self.selected:
                self.move_to(self.square_at(x, y), False)

    def key(self, key):
        if key == pygame.K_LEFT:
            self.view = max(0, self.view - 1)
        elif key == pygame.K_RIGHT:
            self.view = min(len(self.sans), self.view + 1)
        elif key == pygame.K_UP:
            self.view = 0
        elif key == pygame.K_DOWN:
            self.view = len(self.sans)

    def update(self):
        now = time.time()
        passed, self.tick = now - self.tick, now
        if self.screen_name != "game":
            return
        side = self.game.side
        if self.times and self.sans and not self.result and not self.review:
            self.times[side] = max(0, self.times[side] - passed)
            if not self.times[side]:
                self.finish(-side, "lost on time")

        if self.job and self.job[0].done():
            future, kind, ply, state = self.job
            self.job = None
            move, score = future.result()
            states = self.states()
            if ply < len(states) and states[ply] == state:
                self.evals[ply] = score * state[1]
                current = ply == len(self.sans) and not self.result
                if current and kind == "move" and side in self.ai:
                    book = [line[ply] for line in OPENINGS if len(line) > ply and line[:ply] == self.game.names]
                    if self.level == "Easy" and random.random() < 0.25:
                        move = random.choice(self.legal)
                    elif self.level != "Easy" and book:
                        choice = random.choice(book)
                        move = next((m for m in self.legal if name(m) == choice), move)
                    self.play(move)
                elif current and kind == "hint":
                    self.hint, self.want_hint = move, False

        if not self.job:
            ply = len(self.sans)
            if not self.result and side in self.ai and not self.review:
                ms = LEVELS[self.level]
                if self.times:
                    ms = max(50, min(ms, int(self.times[side] * 30)))
                self.submit("move", ply, ms)
            elif self.want_hint:
                self.submit("hint", ply, 1000)
            else:
                wanted = range(ply + 1) if self.review else [self.view]
                for i in wanted:
                    if i not in self.evals and not (i == ply and self.result):
                        self.submit("eval", i, 300)
                        break

    def submit(self, kind, ply, ms):
        game = self.position(ply)
        self.job = self.executor.submit(search, game, ms), kind, ply, game.state()

    def chance(self, score):
        return 1 / (1 + 10 ** (-max(-20, min(20, score)) / 4))

    def mark(self, i):
        if not self.review or i not in self.evals or i + 1 not in self.evals:
            return ""
        side = 1 if i % 2 == 0 else -1
        drop = (self.chance(self.evals[i]) - self.chance(self.evals[i + 1])) * side
        return "??" if drop > 0.2 else "?" if drop > 0.1 else ""

    def buttons(self):
        labels = ["Undo", "New", "Flip", "Hint", "Resign", "Review", "Save", "Load", "Menu"]
        return [(pygame.Rect(690 + i % 3 * 103, 510 + i // 3 * 40, 97, 34), t) for i, t in enumerate(labels)]

    def menu_buttons(self):
        found = []
        for y, group, options in ((190, "mode", MODES), (290, "level", LEVELS), (390, "control", CLOCKS)):
            width = 170
            left = 500 - len(options) * width // 2
            found += [(pygame.Rect(left + i * width, y, width - 10, 44), group, v) for i, v in enumerate(options)]
        return found + [(pygame.Rect(400, 500, 200, 56), "start", "Start game")]

    def first_row(self):
        return max(0, min((self.view - 1) // 2 - 7, (len(self.sans) + 1) // 2 - 14))

    def draw_menu(self):
        write("KairoxZero", (500, 90), face=big, centre=True)
        for text, y in (("Game", 170), ("Engine level", 270), ("Time control", 370)):
            write(text, (500, y), centre=True)
        for rect, group, value in self.menu_buttons():
            button(rect, value, group == "start" or getattr(self, group) == value)

    def draw_board(self):
        state = self.states()[self.view]
        board, side = list(state[0]), state[1]
        last = set()
        if self.view:
            before = self.states()[self.view - 1][0]
            last = {s for s in range(64) if before[s] != board[s]}
        for square in range(64):
            x, y = self.corner(square)
            light = (square // 8 + square % 8) % 2 == 0
            colour = (240, 217, 181) if light else (181, 136, 99)
            if square in last:
                colour = (246, 236, 130) if light else (218, 195, 75)
            if square == self.selected and self.live():
                colour = (130, 170, 100)
            pygame.draw.rect(screen, colour, (x, y, 80, 80))
            if board[square] == side * 6:
                game = self.position(self.view)
                if game.in_check():
                    pygame.draw.circle(screen, (220, 60, 60), (x + 40, y + 40), 39)
            if x == 0:
                write(str(8 - square // 8), (3, y + 2), (90, 60, 40), small)
            if y == 560:
                write("abcdefgh"[square % 8], (x + 68, y + 62), (90, 60, 40), small)

        moving = {}
        if self.anim and self.live():
            part = (time.time() - self.anim[1]) / 0.18
            if part < 1:
                moving = {end: (start, part * part * (3 - 2 * part)) for start, end in self.anim[0]}
        dragged = self.selected if self.drag else None
        for square, piece in enumerate(board):
            if piece and square != dragged and square not in moving:
                screen.blit(images[piece], self.corner(square))
        for end, (start, part) in moving.items():
            (x1, y1), (x2, y2) = self.corner(start), self.corner(end)
            screen.blit(images[board[end]], (x1 + (x2 - x1) * part, y1 + (y2 - y1) * part))

        if self.live():
            for start, end, _ in self.legal:
                if start == self.selected:
                    x, y = self.corner(end)
                    ring = (31, 5) if board[end] else (10, 0)
                    pygame.draw.circle(screen, (60, 60, 60), (x + 40, y + 40), *ring)
        if self.hint and self.live():
            (x1, y1), (x2, y2) = self.corner(self.hint[0]), self.corner(self.hint[1])
            a, b = (x1 + 40, y1 + 40), (x2 + 40, y2 + 40)
            angle = math.atan2(b[1] - a[1], b[0] - a[0])
            head = [(b[0] - 28 * math.cos(angle + d), b[1] - 28 * math.sin(angle + d)) for d in (-0.5, 0.5)]
            pygame.draw.line(screen, (50, 140, 220), a, b, 9)
            pygame.draw.polygon(screen, (50, 140, 220), [b, *head])
        if dragged is not None:
            x, y = pygame.mouse.get_pos()
            screen.blit(images[board[dragged]], (x - 40, y - 40))
        return board

    def draw_panel(self, board):
        score = self.evals.get(self.view, self.evals.get(self.view - 1, 0.0))
        target = self.chance(score)
        label = "M" if abs(score) > 200 else f"{score:+.1f}"
        if self.result and self.live():
            target = (self.result[0] + 1) / 2
            label = {1: "1-0", -1: "0-1", 0: "½"}[self.result[0]]
        height = round(640 * target)
        pygame.draw.rect(screen, (50, 50, 50), (640, 0, 40, 640))
        pygame.draw.rect(screen, (235, 235, 235), (640, 0 if self.flipped else 640 - height, 40, height))
        pygame.draw.rect(screen, (110, 150, 80), (640, 310, 40, 20))
        write(label, (660, 320), centre=True, face=small)

        top = 1 if self.flipped else -1
        for side, y in ((top, 8), (-top, 440)):
            title = "White" if side == 1 else "Black"
            if side in self.ai:
                title += f" (engine, {self.level})"
            write(title, (692, y))
            if self.times:
                left = int(self.times[side])
                write(f"{left // 60}:{left % 60:02d}", (920, y), face=big)
            x = 692
            for code, total in enumerate((8, 2, 2, 2, 1), 1):
                for _ in range(max(0, total - board.count(-side * code))):
                    screen.blit(icons[-side * code], (x, y + 36))
                    x += 17

        status = self.message
        if self.result:
            status = self.result[1]
        elif self.want_hint:
            status = "Finding a hint..."
        write(status, (692, 110), (250, 210, 120))
        if self.review:
            done = len(self.evals)
            write(f"Review: arrows step through ({min(done, len(self.sans))}/{len(self.sans)})", (692, 130), face=small)
        first = self.first_row()
        for i in range(first * 2, min(len(self.sans), first * 2 + 28)):
            x, y = 692 if i % 2 == 0 else 842, 150 + (i // 2 - first) * 20
            if i % 2 == 0:
                write(f"{i // 2 + 1}.", (x, y), (150, 150, 150))
            mark = self.mark(i)
            colour = (240, 90, 80) if mark == "??" else (240, 170, 60) if mark else (235, 235, 235)
            if i + 1 == self.view:
                pygame.draw.rect(screen, (85, 85, 95), (x + 32, y, 90, 20))
            write(self.sans[i] + mark, (x + 36, y), colour)
        for rect, text in self.buttons():
            button(rect, text)

    def draw(self):
        screen.fill((38, 38, 42))
        if self.screen_name == "menu":
            self.draw_menu()
            return
        self.draw_panel(self.draw_board())
        if self.promotion:
            for i, move in enumerate(self.promotion):
                pygame.draw.rect(screen, (245, 245, 245), self.picker(i))
                screen.blit(images[move[2] * self.game.side], self.picker(i))


def main():
    app = App()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                app.key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                app.mouse_down(*event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                app.mouse_up(*event.pos)
        app.update()
        app.draw()
        pygame.display.flip()
        clock.tick(60)
    app.executor.shutdown(cancel_futures=True)
    pygame.quit()


if __name__ == "__main__":
    main()