# ♟️ KairoxZero

**A custom chess engine combining classical search algorithms with neural-network evaluation.**

KairoxZero is an experimental chess engine built using C++ and Python. It combines traditional chess-engine techniques with machine learning to explore position evaluation, self-play training, and engine improvement.

## 🚀 Features

### Chess Engine
- C++ chess engine
- Negamax search with alpha-beta pruning
- Iterative deepening
- Quiescence search
- Transposition tables
- Zobrist hashing
- Move ordering optimizations
- Classical position evaluation

### Neural Network
- Custom neural-network evaluation
- 768-input feature representation
- 64-neuron hidden layer
- Hybrid classical and neural evaluation
- Candidate-versus-champion model experiments

### Training System
- Self-play data generation
- Neural-network training
- Engine match simulations
- Candidate model evaluation
- Stockfish-based training experiments

### Chess Application
- Python and Pygame interface
- Interactive chessboard
- Move validation
- PGN support
- Sound effects
- Engine integration

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| C++ | Chess engine |
| Python | Application and training |
| NumPy | Numerical computation |
| Pygame | Chess interface |
| Matplotlib | Training visualizations |
| Stockfish | External engine and training reference |
| Git | Version control |

## 📁 Project Structure

```text
KairoxZero/
├── assets/             # Images, sounds and icons
├── engine/             # C++ engine and local model files
├── opponents/          # External chess engines
├── src/                # Python application
├── training/           # Training and evaluation scripts
├── backup/             # Local backups
├── build.bat           # Engine build script
├── play.bat            # Launch chess application
├── train.bat           # Launch training
├── .gitignore
└── README.md
```

## ⚙️ Getting Started

### Requirements
- Windows
- Python 3
- C++ compiler supporting C++17
- Python dependencies listed in your environment

### Build the engine

```powershell
.\build.bat
```

### Launch the application

```powershell
.\play.bat
```

### Start training

```powershell
.\train.bat
```

## 🧠 Development Goals

- Improve search efficiency.
- Experiment with neural-network architectures.
- Improve position evaluation.
- Develop stronger self-play training.
- Benchmark against established chess engines.
- Measure playing-strength improvements through controlled matches.

## 🔬 Philosophy

KairoxZero is an ongoing experiment in understanding how classical chess programming and machine learning can work together.

The goal isn't simply to build an engine that plays chess, but to understand the engineering and mathematics behind increasingly capable chess systems.

## 📌 Project Status

**Active Development**

Playing strength, training performance, and future improvements are still being evaluated.

---

*Built with C++, Python, mathematics, and a lot of chess.* ♟️