# kairoxZero

A chess engine and game built with **C++ and Python**. kairoxZero combines alpha-beta search, a handcrafted evaluation and an optional neural network, with a Pygame interface.

**Current goal:** reach 2500 Elo.

## Features

- C++ alpha-beta search with a transposition table and pruning
- Optional `768 → 64 → 1` neural network
- Pygame interface
- Self-play and Stockfish-guided training
- Automated engine matches

## Project Structure

```text
KairoxZero/
├── src/          main.py, rules.py, pgn.py, cpp_engine.py
├── training/     train.py, train_gui.py, sf_train.py, match.py, compare.py, versus.py, share.py
├── engine/       engine.cpp, engine_new.cpp
├── assets/       images, sounds, icons
├── build.bat
├── play.bat
├── train.bat
└── sync.bat, submit.bat, update.bat
```

`engine_new.cpp` is an experimental tapered evaluation that is still being tested.

## Setup Guide (Windows)

**1. Install the tools**

- [Python 3.13](https://www.python.org/downloads/)
- [Git](https://git-scm.com/download/win)
- A C++ compiler: g++ (for example from [MSYS2](https://www.msys2.org/)) or Microsoft's C++ Build Tools

**2. Download the project**

```powershell
git clone https://github.com/nish-here/KairoxZero.git
cd KairoxZero
```

**3. Install the Python packages**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install pygame numpy
```

**4. Build the engine**

```powershell
.\build.bat
```

Wait for `Built engine.exe`. If you use Microsoft's compiler, run this from the Developer Command Prompt.

**5. Play**

```powershell
.\play.bat
```

## Train the Engine for Me

You can use your computer to help make kairoxZero stronger.

**First time only**

1. Finish the setup guide.
2. Create a [GitHub account](https://github.com/signup).
3. Install [GitHub CLI](https://cli.github.com/), open a new terminal and run `gh auth login`.

**Each time**

1. Run `.\sync.bat` to get the latest network.
2. Run `.\train.bat`, leave the mode on **Self-play** and press **Start**.
3. Keep the computer plugged in. It will use most of your CPU.
4. Press **Stop** when you are done.
5. If **Networks kept** went up, run `.\submit.bat`. This sends your network as a pull request.

## For the Maintainer

Run `.\update.bat`. It tests each submitted network over 400 games and accepts it only if it scores at least 55%. Old networks are saved in `engine\backup`, and an accepted network is published as a new release.

## Current Experiments

Three setups against Stockfish limited to 2000 Elo, using the old (non-tapered) evaluation:

| Configuration | Score |
|---|---:|
| Stockfish-taught network | 11.5/17 |
| No neural network | about 11/19 |
| Self-play network | 9/17 |

These are partial results from 30-game runs. The differences are too small to show which setup is strongest.