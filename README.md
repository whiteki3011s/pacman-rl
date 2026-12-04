# Pac-Man + Reinforcement Learning (PPO / Neuro-Symbolic Shield)

A deterministic, headless grid-based Pac-Man RL testbed spanning **10 progressive levels** (Levels 1–5 compact `15×15` corridors; Levels 6–10 classic `31×28` arcade layouts) with canonical Blinky / Pinky / Inky / Clyde ghost AI, a 3-star scoring progression, human play + web demo, and Stable-Baselines3 (`PPO`, `DQN`, optional `sb3-contrib` `MaskablePPO`) agents evaluated under strict multi-seed benchmarks.

> Full reproducibility audit, raw per-episode CSVs, LaTeX-ready Markdown tables, and publication figures (`PNG` + `PDF`) live in [`results/paper_data/REPORT.md`](results/paper_data/REPORT.md).

---

## Setup & Tests

### Install via pip (`pacman-rl`)
```bash
# Core headless engine, Gymnasium PacmanEnv & BFS/Random/Shield bots:
pip install pacman-rl

# With RL training (PyTorch, Stable-Baselines3, MaskablePPO):
pip install "pacman-rl[rl]"

# Full install (RL + Pygame GUI + GIF/chart tooling):
pip install "pacman-rl[all]"
```

```python
from pacman_rl import PacmanEnv, PacmanGame, BFSBot, get_level

env = PacmanEnv(level_id=6)
obs, info = env.reset(seed=0)
```

Installed CLI entry points: `pacman-rl-play`, `pacman-rl-train`, `pacman-rl-eval`, `pacman-rl-record`.

### Local Development Setup
```bash
pip install -e ".[all]"   # or: pip install -r requirements.txt
python -m unittest discover tests -v      # 19 unit tests should pass
```

**Measured Environment Throughput (Apple M5, Python 3.14.8, PyTorch 2.15.0):**
- Headless engine (`PacmanGame` on Level 1, 3 trials × 50k steps): **`347,639.55 ± 1,651.27 steps/sec`**
- Complete test suite: **19 / 19 tests pass** (`0.010s`)

---

## Run & Ablation CLI Commands
| Task | Command |
|---|---|
| Human play (Pygame GUI) | `python play.py` (or `--level 2`) |
| Watch algorithmic BFS baseline | `python play.py --ai bfs --level 2` |
| Train PPO on single level | `python train.py --level 1 --timesteps 300000` |
| Train with 3-star auto-advance | `python train.py --auto-advance --resume checkpoints/ppo_075.zip --timesteps 1500000` |
| Train sequential / interleaved curriculum | `python train.py --curriculum --timesteps 1500000` (add `--random-level` for interleaved) |
| Ablation training flags (`train.py`) | `--algo {ppo,dqn,maskable_ppo}`, `--no-step-decay`, `--no-adaptive-pool` |
| Evaluate checkpoints (`evaluate.py`) | `python evaluate.py --episodes 50` |
| Single-model / shield ablation eval | `python evaluate.py --model checkpoints/level_1_3stars.zip --levels 1 --no-masked --no-evasion --no-anti-stall` |
| Watch trained agent | `python play.py --ai ppo --model checkpoints/level_1_3stars.zip --level 1` |
| Record side-by-side comparison GIF | `python record.py --level 1 --model checkpoints/level_1_3stars.zip` |
| Reproduce multi-seed eval & figures | `python results/paper_data/run_evals.py && python results/paper_data/make_paper_figures.py` |

---

## Verified Empirical Results (Multi-Seed Benchmarks)

All evaluation metrics below come from **`N = 100` episodes × 5 seeds (`n = 500` episodes per cell)** with **95% Wilson CIs** (win rates) and **10,000-resample bootstrap 95% CIs** (scores, wall collisions).

![Multi-Seed Agent Comparison Across Levels 1-5](results/paper_data/figures/fig1_task2_agents.png)

### 1. Levels 1–5 Benchmark (`n = 500` per row)
Checkpoints: L1=`checkpoints/level_1_3stars.zip`, L2=`checkpoints/level_2_final_ppo100.zip`, L3=`checkpoints/level_3_3stars.zip`, L4–L5=`checkpoints/level_5_final.zip`. ([Full table](results/paper_data/tables/task2_multiseed_summary.md) | [Raw CSV](results/paper_data/raw/task2_multiseed_episodes.csv))

| Level | Agent | Win Rate (95% Wilson CI) | Score Mean [95% CI] | Pellets Mean | Wall Hits / Ep |
|---:|---|---|---|---:|---:|
| L1 | Uniform Random | `0.00%` [0.00%, 0.76%] | `35.0` [29.6, 40.8] | 26.5 | 84.2 |
| L1 | BFSBot (search oracle) | **`100.00%`** [99.24%, 100.00%] | **`1676.5`** [1659.9, 1693.6] | 113.0 | 0.0 |
| L1 | Shield + Uniform Random | **`98.00%`** [96.36%, 98.91%] | `1138.8` [1124.0, 1153.5] | 113.0 | 0.0 |
| L1 | Shield + Untrained PPO (`ppo_000`) | `0.00%` [0.00%, 0.76%] | `466.8` [449.5, 484.5] | 78.5 | 0.0 |
| L1 | Raw PPO (no shield) | `54.00%` [49.62%, 58.32%] | `1149.8` [1123.9, 1174.8] | 110.5 | 98.3 |
| L1 | **Full Smart PPO Shield** | **`100.00%`** [99.24%, 100.00%] | `1488.2` [1475.4, 1500.9] | 113.0 | 0.0 |
| L2 | Uniform Random | `0.00%` [0.00%, 0.76%] | `38.4` [32.5, 44.7] | 24.6 | 68.0 |
| L2 | BFSBot (search oracle) | **`100.00%`** [99.24%, 100.00%] | `1630.9` [1615.9, 1646.1] | 113.0 | 0.0 |
| L2 | Shield + Uniform Random | `76.80%` [72.90%, 80.29%] | `1142.4` [1117.4, 1166.2] | 110.3 | 0.0 |
| L2 | Raw PPO (no shield) | `0.00%` [0.00%, 0.76%] | `961.6` [938.8, 985.1] | 105.1 | 133.4 |
| L2 | **Full Smart PPO Shield** | **`94.80%`** [92.49%, 96.43%] | **`1791.2`** [1773.0, 1809.2] | 112.6 | 0.0 |
| L3 | BFSBot (search oracle) | **`95.60%`** [93.43%, 97.08%] | **`1700.9`** [1679.1, 1721.9] | 112.9 | 0.0 |
| L3 | Shield + Uniform Random | `13.80%` [11.05%, 17.10%] | `983.6` [954.5, 1012.8] | 91.7 | 0.0 |
| L3 | Full Smart PPO Shield | `14.60%` [11.77%, 17.96%] | `1331.7` [1306.3, 1357.5] | 101.4 | 0.0 |
| L4 | BFSBot (search oracle) | **`51.00%`** [46.63%, 55.36%] | **`1644.7`** [1612.7, 1677.0] | 99.8 | 0.0 |
| L4 | Full Smart PPO Shield | `3.80%` [2.45%, 5.86%] | `1249.4` [1228.2, 1270.7] | 89.6 | 0.0 |
| L5 | BFSBot (search oracle) | **`50.80%`** [46.43%, 55.16%] | **`1485.5`** [1458.8, 1511.5] | 102.9 | 0.0 |
| L5 | Full Smart PPO Shield | `0.00%` [0.00%, 0.76%] | `947.7` [925.8, 970.1] | 75.0 | 0.0 |

### 2. Levels 6–10 Classic Arcade Grids (`31×28`, `n = 500` / cell)
Evaluated on `checkpoints/ppo_100.zip` ([Full table](results/paper_data/tables/task1_6to10_and_raw_ppo000_summary.md)):
- **`Raw PPO (ppo_100)`:** `0.00% [0.00%, 0.76%]` wins on all levels L6–L10; `0.0` score on L6/L7/L9, `3.8` on L8, `148.7` on L10 (`368.9–588.0` wall collisions/ep).
- **`Smart PPO Shield (ppo_100)`:** `0.00% [0.00%, 0.76%]` wins on L6–L10 (`1,974.6` L6, `2,205.9` L7, `2,117.9` L8, `1,554.6` L9, `1,970.0` L10; `0.00` stars).
- **`BFSBot (alone)`:** achieves **`32.40%`** wins on L6 (`2,795.5`, `121` three-star clears), `1.40%` L7 (`3,075.5`), `2.80%` L8 (`2,911.3`), `0.80%` L9 (`2,883.6`), and **`24.80%`** wins on L10 (`2,815.5`, `17` three-star clears).

---

## Key Controlled Ablations & Honest Findings

![Shield Stage Ablations Across Levels 1-3](results/paper_data/figures/fig2_task3_ablations.png)

1. **Neuro-Symbolic Shield Decomposition (Task 3, `n=500`):**
   - Stage 1 (**Legal Action Masking**) alone guarantees **`0.0 [0.0, 0.0]` wall collisions** across 25,000+ episodes (removing it drops L1 wins from `100.00%` to `36.20%` with `26.0` wall hits even when evasion + anti-stall remain active).
   - Stage 4 (**Anti-Stall BFS**) is the primary win-rate driver on L2 (`0.00%` wins without it -> `91.00%` with Masking+Anti-Stall -> `94.80%` with Full Shield).
   - **Shield vs. Policy Attribution:** On L1, `Shield + Uniform Random` already hits `98.00%` wins (`1,138.8` score). The learned PPO policy adds real value on L2 (`94.80%` wins / `1,791.2` score vs `76.80%` / `1,142.4` for `Shield + Random`), while standalone `BFSBot` outperforms `Smart PPO Shield` on L3–L10.
   - **Level 3 3-Star Mastery Caveat:** Multi-seed evaluation of `level_3_3stars.zip` measures `14.60%` wins and **`2.40%` (`12/500`)** 3-star clears.
2. **Reward-Shaping Step-Decay Ablation (Task 4, L1, 102,400 steps × 3 seeds):**
   - Reduced from 500k to 102,400 steps due to CPU budget; with `step_decay` enabled, Shielded PPO reaches `7.33% [5.27%, 10.12%]` wins, `567.2` score, and `95.6` pellets vs `0.00%`, `373.8` score, `79.3` pellets, and full `600.0`-step timeouts when `step_decay` is disabled. ([Details](results/paper_data/tables/task4_reward_ablation_summary.md))
3. **Spatial Transfer Bridge (`AdaptiveAvgPool2d(15,15)`, Task 5, L6 `31×28`, 51,200 steps × 3 seeds):**
   - Transferring `checkpoints/level_5_final.zip` (`15×15`) to Level 6 (`31×28`) via `AdaptiveAvgPool2d((15,15))` trains 39% faster (`1,023–1,032s` vs `1,661–1,759s`), raises critic explained variance to **`0.970–0.980`** (`0.988` max), lifts Raw pellet collection 10× (`41.3` vs `4.0`), and lifts Shielded L6 score to **`1,584.5`** (`196.7` pellets) vs `1,275.0` (pooled scratch) and `930.4` (unpooled `64×31×28` flatten) — though all variants remain at `0.00%` L6 wins at 51.2k steps. ([Figure](results/paper_data/figures/fig4_task5_spatial_bridge.png) | [Table](results/paper_data/tables/task5_spatial_bridge_summary.md))
4. **Algorithmic Baselines without Symbolic Override (Task 6, L1 & L2, 102,400 steps × 3 seeds):**
   - On L1 / L2 at 102,400 steps (`n=450`): Raw `PPO` scores `0.9` / `4.2` (`195.5` / `189.0` wall hits); `MaskablePPO` (legal-action masking only) eliminates wall hits (`0.0`) and reaches `381.3` / `391.3`; `DQN` (unmasked) reaches **`572.4`** / **`797.9`** despite `131.9` / `117.5` wall hits (`0.00%` wins for all three without the BFS anti-stall shield). ([Figure](results/paper_data/figures/fig5_task6_baselines.png) | [Table](results/paper_data/tables/task6_baselines_summary.md))
5. **Sequential vs. Interleaved Multi-Level Training (Task 7):**
   - Sequential curriculum `ppo_100.zip` suffers severe catastrophic forgetting on Raw L1 (`0.0` score, `5.0` pellets, `193.0` wall hits vs `1,252.3` score on L5), while Shielded sequential keeps `14.80%` (L1) and `17.20%` (L2). Interleaved `--random-level` (`102.4k` steps × 3 seeds) distributes pellets evenly (`65.8–106.7` Shielded across L1–L5) without forgetting collapse. ([Table 7a](results/paper_data/tables/task7_seq_curriculum_summary.md) | [Table 7b](results/paper_data/tables/task7b_interleaved_summary.md))

---

## Project Structure
```
constants.py              actions, scoring, mode timers
engine.py                 headless deterministic game engine (no pygame)
ghosts.py                 Blinky / Pinky / Inky / Clyde target-tile AI + scatter/chase/frightened
levels.py / levels.json   10-level configs, star thresholds, progress.json, levels/maze_01..10.txt
observation.py            (6, H, W) state tensor encoding
env.py                    Gymnasium PacmanEnv + --no-step-decay toggle
bots.py                   RandomPolicy, BFSBot, ShieldedPolicy, PPOPolicy (modular 4-stage shield)
train.py                  GridCNN / FlatGridCNN, PPO / DQN / MaskablePPO, curriculum / --random-level
evaluate.py               Monte Carlo evaluator + --masked / --evasion / --anti-stall CLI toggles
play.py / record.py       Pygame renderer & side-by-side comparison GIF generator
results/paper_data/       Full empirical audit (REPORT.md, raw/*.csv, tables/*.md, figures/*.png|pdf)
tests/                    19 deterministic unit tests
```

---

## License
This project (**Pac-Man + Reinforcement Learning (`pacman-rl`)**) is released under the [MIT License](LICENSE).
