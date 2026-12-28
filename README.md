

# kairoxZero

A chess engine and game built with **C++ and Python**. kairoxZero combines alpha-beta search, chess evaluation techniques, and an optional neural network to play chess through a Pygame interface.

## Overview

kairoxZero is an experimental chess engine focused on improving playing strength through search improvements, evaluation tuning, and neural-network training.

**Current goal:** Reach a playing strength of 2500 Elo.

## Features

- C++ alpha-beta search
- Transposition table
- Search pruning
- Tapered evaluation
- Optional neural-network evaluation
- Pygame graphical interface
- Self-play training
- Stockfish-guided training
- Automated engine match comparisons

## Engine Architecture

The core engine is written in C++ and uses alpha-beta search with several search optimizations.

The optional neural network has the architecture:

`768 → 64 → 1`

It is loaded from `engine/net.bin` when neural-network evaluation is enabled.

## Neural Networks

| File | Description |
|---|---|
| `net.bin` | Self-play trained network |
| `net_new.bin` | Stockfish-taught network |
| `net_off.bin` | Older network |

These are local model files and are not intended to be uploaded to the public repository.

## Project Structure

```text
kairoxZero/
│
├── src/
│   ├── main.py
│   ├── rules.py
│   ├── pgn.py
│   └── cpp_engine.py
│
├── training/
│   ├── train.py
│   ├── train_gui.py
│   ├── sf_train.py
│   ├── match.py
│   └── compare.py
│
├── engine/
│   ├── engine.cpp
│   └── engine.exe
│
├── assets/
│   ├── images/
│   ├── sounds/
│   └── icons/
│
├── opponents/
│   └── stockfish/
│
├── build.bat
├── play.bat
└── train.bat
```

## Tech Stack

- **C++** — chess engine and search
- **Python 3.13** — GUI, training, and match automation
- **Pygame** — graphical interface
- **NumPy** — neural-network and training data operations
- **Stockfish** — external chess opponent and training teacher

## Current Experiments

The current experiment compares three engine configurations against Stockfish 2000:

| Configuration | Score |
|---|---:|
| Stockfish-taught network | 11.5/17 |
| No neural network | ~11/19 |
| Self-play network | 9/17 |

These are preliminary results from an ongoing 30-game comparison per configuration. They are not yet conclusive.

The Stockfish-taught network is currently leading, but more games are needed before drawing a reliable conclusion.

## Running the Project

On Windows, activate the virtual environment and use the batch scripts.

```powershell
.venv\Scripts\activate
```

Launch the game:

```powershell
play.bat
```

Start training:

```powershell
train.bat
```

Build the C++ engine:

```powershell
build.bat
```

## Development Goals

- Improve search efficiency
- Tune evaluation functions
- Improve neural-network training
- Compare self-play and teacher-guided learning
- Strengthen playing performance
- Work towards the 2500 Elo goal

## Status

kairoxZero is actively being developed. Search, evaluation, and neural-network experiments are ongoing.


