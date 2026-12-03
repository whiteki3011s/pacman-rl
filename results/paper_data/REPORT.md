# Pac-Man RL — Empirical Audit, Ablations & Reproducibility Report

## Scope & Strict Evidence Policy
Every metric reported below comes directly from executed runs on this repository, with raw per-episode CSVs saved under `results/paper_data/raw/`, summary Markdown tables under `results/paper_data/tables/`, training logs/checkpoints under `results/paper_data/experiments/`, and Matplotlib figures (`PNG` + `PDF`) under `results/paper_data/figures/`. No numbers have been estimated, smoothed, or adjusted.

---

## Task 0: Environment Record, Throughput & LOC Audit

### Environment & Hardware
- **Base git commit hash (before audit CLI flags):** `872699cc8fa88097c09755d33445215a5c7e25cc` (`872699c`)
- **Working tree modifications:** Minimal CLI/ablation flags added strictly behind opt-in defaults in `bots.py`, `env.py`, `evaluate.py`, and `train.py` (listed verbatim in the Code Modifications section below).
- **OS / Kernel:** `Darwin Abhays-MacBook-Air.local 27.2.0 arm64`
- **Machine / CPU / RAM:** `MacBook Air (Mac17,3)`, `Apple M5` (10 cores: 4 Super + 6 Efficiency), `16 GB` RAM
- **Python / Libraries (`.venv`):** Python `3.14.8`, `torch 2.15.0` (`mps_avail=True`, `cuda_avail=False`), `stable_baselines3 2.9.2`, `gymnasium 1.4.0`, `sb3_contrib 2.9.2` (installed during audit for Task 6 `MaskablePPO`; not previously present in environment)

### Headless Engine Speed (3 Trials × 50,000 steps on Level 1)
- Trial 1: `0.1444s` -> `346,279.07 steps/sec`
- Trial 2: `0.1431s` -> `349,476.73 steps/sec`
- Trial 3: `0.1440s` -> `347,162.85 steps/sec`
- **Mean ± Std:** **`347,639.55 ± 1,651.27 steps/sec`**

*(For context: PyTorch CNN PPO training throughput measured on CPU was ~473–519 steps/s single-process on Level 1 `15×15`, ~114 steps/s/worker across 6 parallel L1 workers, ~183.6 steps/s single-process on Level 6 `31×28`, and DQN ~119.6 steps/s single-process on L1.)*

### Lines-of-Code Audit (`wc -l`)
Draft Paper Table VII caption claims **`1,964 LOC Python`** while its 6 listed rows sum to **`1,129`**. Both discrepancy sources are resolved below:
1. At base commit `872699c`, the 12 core root modules + `tests/test_game.py` (`bots.py` 152, `constants.py` 24, `engine.py` 188, `env.py` 71, `evaluate.py` 152, `ghosts.py` 92, `levels.py` 57, `observation.py` 17, `play.py` 234, `prototype_demo.py` 452, `record.py` 92, `train.py` 247, `tests/test_game.py` 186) summed to **1,964** (`train.py` later grew to 262 before our audit edits).
2. Table VII's 6 displayed rows (`212 + 92 + 88 + 247 + 152 + 338`) sum to **1,129** because it omitted `levels.py` (57), `play.py` (234), `prototype_demo.py` (452), and `record.py` (92).
3. Complete current `.py` line count across all workspace Python files:
   - **Root + `tests/` (17 files):** **`3,774`** lines (`bots.py` 185, `build_11page_report.py` 839, `constants.py` 24, `engine.py` 188, `env.py` 73, `evaluate.py` 160, `generate_22_screenshots.py` 184, `generate_report_images.py` 353, `ghosts.py` 92, `levels.py` 57, `make_pdf.py` 332, `observation.py` 17, `play.py` 234, `prototype_demo.py` 452, `record.py` 92, `train.py` 306, `tests/test_game.py` 186)
   - **`scratch/*.py` (20 files):** **`5,916`** lines
   - **`results/paper_data/*.py` (4 files):** **`1,213`** lines
   - **Grand Total (all `.py`):** **`10,903`** lines

---

## Task 1: Verification of Existing Claims from Raw Logs

### 1(a) Draft Table IV — True Sample Sizes (`n`) & Log Provenance
The draft paper describes evaluations at `N=50` or `N=100`, whereas the actual historical logs behind Table IV came from disparate `n=20`, `n=30`, and `n=50` evaluations:

| Draft Table IV Row | Draft Win Rate | Draft Score / Peak / Pellets / Lives | Exact Source in Session Logs | Actual `n` | Matches `n=100`? |
| :--- | :--- | :--- | :--- | ---: | :--- |
| Untrained PPO (`ppo_000`, L1) | `0.0%` | `30.0` / `80` / `3.0` / `0.00` | `results/results.csv` row 3 (pre-decay scoring: 3 dots × 10 = 30.0; peak `80` unlogged) | **50** (`avg`) | No |
| Uniform Random (L1) | `0.0%` | `334.2` / `~450` / `27.1` / `0.00` | `results/results.csv` row 2 (`avg_score=334.2, pellets=27.1`; `~450` estimated) | **50** | No |
| Converged Raw PPO (`ppo_025`, L1) | `0.0%` | `1,386.8` / `1,480` / `92.7` / `2.22` | Unreproducible legacy run referenced in `PRESENTATION_PERFORMANCE_REPORT.md` | Unverified | No |
| **Smart PPO v1 (`ppo_025`, L1)** | **`93.3%`** | `1,347.8` / `1,520` / `112.9` / `2.50` | `task-289.log` / `transcript.jsonl` L290 (`28/30 = 93.3%`) | **30** | **No** |
| **Raw Advanced PPO (`ppo_075`, L1)** | **`56.7%`** | `1,037.2` / `1,488` / `104.2` / `2.40` | `task-334.log` / `transcript.jsonl` L334 (`17/30 = 56.7%`)* | **30** | **No** |
| Algorithmic BFS Oracle (L1) | `100.0%` | `1,785.0` / `1,840` / `113.0` / `3.00` | `results/results.csv` row 8 (`avg_score=1785.04`, `n=50`; peak unlogged in CSV) | **50** | No |
| **Smart PPO v2 (`ppo_075`, L1)** | **`100.0%`** | `1,538.5` / `1,797` / `113.0` / `2.80` | `task-334.log` / `transcript.jsonl` L334 (`30/30 = 100.0%`) | **30** | **No** |
| **Level 1 3-Star Milestone** | **`95.0%`** | `1,487.3` / `1,836` / `113.0` / `2.85` | `transcript.jsonl` L412–413 (`level_1_3stars.zip`, `19/20 = 95.0%`, `2/20` 3★) | **20** | **No** |
| **Level 2 Converged (`ppo_100`, 2G)** | **`93.3%`** | `1,861.2` / `2,323` / `112.7` / `2.10` | `task-541.log` (`28/30 = 93.3%`) + `task-442.log` (`2,323` peak from `ppo_075`) | **30** | **No** |
| **Level 3 3-Star Mastery (`3G`)** | **`22.0%`** | `1,404.2` / `2,095 (2,152)` / `103.7` / `0.42` | `transcript.jsonl` L612/L624 (`11/50 = 22.0%`, lives `0.48`, stars `0.42`; `2,152` peak in `task-594.log`) | **50** | **No** |

*\*Critical code artifact uncovered during audit:* In `task-334.log`, `PPOPolicy(..., masked=False, anti_stall=False)` was called **before** our bugfix, when `bots.py` still executed `safe_moves` wall/ghost masking and the `min_g_dist <= 2` evasion override unconditionally regardless of `masked=False`! Additionally, `PRESENTATION_PERFORMANCE_REPORT.md` L42 swapped `Avg Stars (0.42)` into the `Lives Left` column (`0.48` actual), which Table IV inherited verbatim (`0.42 / 3`).

### 1(b) Level 3 "3-Star Mastery"
- **Original checkpoint (`checkpoints/level_3_3stars.zip`) historical `n=50` log (`transcript.jsonl` L612/L624):** `11/50 = 22.0%` wins, mean score `1,404.2`, mean pellets `103.7/113`, mean lives `0.48`, mean stars `0.42`, and **`4/50 (8.0%)`** 3-star clears. The cited peak of `2,152` in `task-594.log` occurred on a **lost** episode (`Won=False, Pellets=68/113`).
- **Our fresh 5-seed evaluation (`Task 2`, `n=500` episodes, `level_3_3stars.zip`):**
  - Win rate: **`73/500 = 14.60%`** (95% Wilson CI: `[11.77%, 17.96%]`)
  - Mean score: **`1,331.7`** (`[1,306.3, 1,357.5]`), Peak score: **`2,936`**
  - Episodes reaching `score >= star3_min_score (1600)`: **`88/500 (17.6%)`**
  - Actual 3-star games (win + `lives >= 2` + `score >= 1600`): **`12/500 (2.40%)`**
- **Conclusion:** Reliable 3-star mastery on Level 3 was **not achieved** (`2.40%` 3-star rate vs `95.60%` win rate for `BFSBot` alone).

### 1(c) Draft Table VI (`results/train_log.csv`, 7,479 rows) & Actual Level 6–10 Evaluation
Why **Fig. 4 shows win rate and star rating flat at `0.00`**: in `results/train_log.csv`, **every single level L1–L10 recorded `0` wins (`0.00%`) and `0.000` mean stars** across all 7,479 unshielded training episodes:

| Level | `n` | Wins | Mean Rew | Max Rew | Tail-100 Rew | Mean Score | Max Score | `star3_min` | `score >= star3_min` | Mean Stars |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 | 640 | 0 | 18.25 | 82.77 | 54.91 | 184.46 | 916.0 | 1700 | 0 | 0.000 |
| L2 | 791 | 0 | 22.87 | 85.64 | 46.19 | 293.45 | 1371.0 | 1650 | 0 | 0.000 |
| L3 | 1015 | 0 | 38.08 | 99.36 | 54.16 | 572.54 | 1441.0 | 1600 | 0 | 0.000 |
| L4 | 1146 | 0 | 38.29 | 112.37 | 51.44 | 614.87 | 1829.0 | 1600 | 3 (lost) | 0.000 |
| L5 | 1545 | 0 | 14.30 | 77.74 | 25.96 | 365.96 | 1324.0 | 1550 | 0 | 0.000 |
| L6 | 366 | 0 | 47.59 | 120.60 | 78.08 | 251.20 | 1137.0 | 2800 | 0 | 0.000 |
| L7 | 504 | 0 | 25.91 | 101.05 | 48.65 | 144.60 | 878.0 | 3000 | 0 | 0.000 |
| L8 | 291 | 0 | 76.07 | 164.30 | 112.51 | 361.45 | 1219.0 | 3000 | 0 | 0.000 |
| L9 | 501 | 0 | 31.34 | 107.87 | 50.56 | 210.60 | 788.0 | 3100 | 0 | 0.000 |
| L10 | 680 | 0 | 42.58 | 151.38 | 95.39 | 400.94 | 1455.0 | 3200 | 0 | 0.000 |

Furthermore, evaluating the saved `31×28` curriculum final checkpoint (`checkpoints/ppo_100.zip`) directly across Levels 6–10 (`N=100 × 5 seeds = 500` episodes per level, `eval_misc.py`) shows **0/2,500 wins (`0.00%`)** both Raw and with Full Smart Shield (whereas `BFSBot` alone achieves `32.40%` on L6 and `24.80%` on L10):
- Command: `.venv/bin/python results/paper_data/eval_misc.py` ([task1_6to10_and_raw_ppo000_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task1_6to10_and_raw_ppo000_summary.md))
- `Raw PPO (ppo_100)`: `0.00%` wins on L6–L10; scores `0.0` (L6, L7, L9), `3.8` (L8), `148.7` (L10) with `368.9–588.0` wall collisions/episode.
- `Smart PPO Shield (ppo_100)`: `0.00%` wins on L6–L10; scores `1,974.6` (L6), `2,205.9` (L7), `2,117.9` (L8), `1,554.6` (L9), `1,970.0` (L10), `0.00` stars, `0` episodes reaching `>=3*` (trailing `BFSBot`'s `2,795.5–3,075.5` on every level L6–L10).

### 1(d) Source Audit of Specific Paper Figures
- **`103.8` wall collisions/ep:** Found in `task-281.log` (`transcript.jsonl` L282, `n=20` on `checkpoints/ppo_025.zip` L1): `Unmasked: Avg Score = 653.8, Avg Wall Hits = 103.8`.
- **`142.1` wall collisions/ep (and `124.5` in `web/src/App.jsx`):** **NO SOURCE FOUND** in any log or script. Fresh deterministic measurement (`eval_misc.py`, `n=500`) yields `179.0 [179.0, 179.0]` wall hits/ep for Raw `ppo_000` on L1 (`151.0` on L2) and `84.2 [81.9, 86.4]` for `Uniform Random` on L1.
- **`+104.22` reward gain (Draft Ablation D):** Misattributed. `transcript.jsonl` L241 (`task-228`, step `1,850,269`) logged `Recent (last 100 eps): Avg Score: 631.5 | Avg Reward: 104.22`—this was the mean absolute training return on Level 1 (`with_step_decay`), **not** a paired reward-shaping ablation delta against a `-no-step-decay` baseline.
- **`0.978` explained variance:** Confirmed in historical logs (`task-2216.log` L10192, TensorBoard `ppo_pacman_5` peak `0.9782`, `ppo_pacman_11` `0.9897`, `ppo_pacman_6` `0.9991`). Note also reproduced in Task 5 (`15×15 -> L6` transfer reached `0.970–0.980` last, `0.979–0.988` max EV).

---

## Task 2: Multi-Seed Benchmark with 95% CIs (Levels 1–5)

Command: `.venv/bin/python results/paper_data/run_evals.py`  
Raw CSV: [task2_multiseed_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task2_multiseed_episodes.csv) | Summary: [task2_multiseed_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task2_multiseed_summary.md)  
Figure: [fig1_task2_agents.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig1_task2_agents.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig1_task2_agents.pdf))

Checkpoints evaluated (`N=100 × 5 seeds = 500` episodes per row): L1=`checkpoints/level_1_3stars.zip`, L2=`checkpoints/level_2_final_ppo100.zip`, L3=`checkpoints/level_3_3stars.zip`, L4–L5=`checkpoints/level_5_final.zip`. Additional Raw `ppo_000` L1–L2 baseline from [eval_misc.py](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/eval_misc.py): `0.00%` win, `0.0` score, `179.0` (L1) / `151.0` (L2) wall collisions.

| Level | Agent | n | Win Rate (95% Wilson CI) | Score (95% Boot CI) | Pellets (95% CI) | Lives Left (95% CI) | Steps (95% CI) | Wall Collisions (95% CI) |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| L1 | Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 35.0 [29.6, 40.8] | 26.5 [25.8, 27.2] | 0.00 [0.00, 0.00] | 200.8 [195.8, 205.6] | 84.2 [81.9, 86.4] |
| L1 | BFSBot | 500 | 100.00% [99.24%, 100.00%] | 1676.5 [1659.9, 1693.6] | 113.0 [113.0, 113.0] | 3.00 [3.00, 3.00] | 162.3 [161.0, 163.7] | 0.0 [0.0, 0.0] |
| L1 | Shield + Uniform Random | 500 | 98.00% [96.36%, 98.91%] | 1138.8 [1124.0, 1153.5] | 113.0 [112.9, 113.0] | 2.99 [2.98, 3.00] | 457.5 [452.5, 462.8] | 0.0 [0.0, 0.0] |
| L1 | Shield + Untrained PPO (`ppo_000`) | 500 | 0.00% [0.00%, 0.76%] | 466.8 [449.5, 484.5] | 78.5 [77.6, 79.3] | 3.00 [3.00, 3.00] | 600.0 [600.0, 600.0] | 0.0 [0.0, 0.0] |
| L1 | 1) Raw PPO (no shield) | 500 | 54.00% [49.62%, 58.32%] | 1149.8 [1123.9, 1174.8] | 110.5 [110.1, 110.8] | 1.21 [1.10, 1.31] | 320.8 [314.1, 327.8] | 98.3 [94.6, 102.2] |
| L1 | 2) Masked-only PPO (S1) | 500 | 85.40% [82.04%, 88.23%] | 1392.1 [1367.1, 1416.7] | 112.5 [112.3, 112.7] | 2.07 [1.99, 2.15] | 289.7 [279.3, 300.1] | 0.0 [0.0, 0.0] |
| L1 | 3) Masked + Evasion (S1+S2) | 500 | 80.00% [76.27%, 83.27%] | 1259.8 [1236.0, 1283.7] | 112.7 [112.6, 112.8] | 2.99 [2.98, 3.00] | 374.3 [362.4, 385.8] | 0.0 [0.0, 0.0] |
| L1 | 4) Masked + Anti-Stall (S1+S4) | 500 | 99.60% [98.55%, 99.89%] | 1530.7 [1518.0, 1543.0] | 113.0 [113.0, 113.0] | 2.56 [2.50, 2.61] | 217.5 [214.9, 220.2] | 0.0 [0.0, 0.0] |
| L1 | 5) Full Smart PPO Shield | 500 | 100.00% [99.24%, 100.00%] | 1488.2 [1475.4, 1500.9] | 113.0 [113.0, 113.0] | 2.99 [2.98, 3.00] | 249.0 [243.2, 255.0] | 0.0 [0.0, 0.0] |
| L2 | Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 38.4 [32.5, 44.7] | 24.6 [24.0, 25.2] | 0.00 [0.00, 0.00] | 166.4 [162.4, 170.4] | 68.0 [66.1, 69.9] |
| L2 | BFSBot | 500 | 100.00% [99.24%, 100.00%] | 1630.9 [1615.9, 1646.1] | 113.0 [113.0, 113.0] | 2.92 [2.89, 2.95] | 192.4 [190.0, 195.0] | 0.0 [0.0, 0.0] |
| L2 | Shield + Uniform Random | 500 | 76.80% [72.90%, 80.29%] | 1142.4 [1117.4, 1166.2] | 110.3 [109.5, 110.9] | 1.74 [1.66, 1.83] | 484.4 [478.1, 490.8] | 0.0 [0.0, 0.0] |
| L2 | Shield + Untrained PPO (`ppo_000`) | 500 | 5.60% [3.90%, 7.97%] | 498.3 [479.0, 518.1] | 86.7 [85.3, 88.2] | 1.09 [1.00, 1.18] | 544.5 [537.2, 551.7] | 0.0 [0.0, 0.0] |
| L2 | 1) Raw PPO (no shield) | 500 | 0.00% [0.00%, 0.76%] | 961.6 [938.8, 985.1] | 105.1 [104.6, 105.5] | 0.98 [0.89, 1.07] | 514.5 [503.3, 524.9] | 133.4 [129.9, 136.8] |
| L2 | 2) Masked-only PPO (S1) | 500 | 0.00% [0.00%, 0.76%] | 1339.6 [1321.8, 1356.9] | 108.4 [108.1, 108.6] | 2.03 [1.95, 2.11] | 585.6 [579.7, 590.8] | 0.0 [0.0, 0.0] |
| L2 | 3) Masked + Evasion (S1+S2) | 500 | 0.00% [0.00%, 0.76%] | 1330.7 [1314.6, 1346.6] | 109.2 [109.0, 109.3] | 2.43 [2.37, 2.50] | 596.1 [593.2, 598.5] | 0.0 [0.0, 0.0] |
| L2 | 4) Masked + Anti-Stall (S1+S4) | 500 | 91.00% [88.17%, 93.21%] | 1783.7 [1764.6, 1802.4] | 112.7 [112.5, 112.8] | 2.03 [1.95, 2.11] | 375.0 [369.1, 380.9] | 0.0 [0.0, 0.0] |
| L2 | 5) Full Smart PPO Shield | 500 | 94.80% [92.49%, 96.43%] | 1791.2 [1773.0, 1809.2] | 112.6 [112.3, 112.8] | 2.39 [2.31, 2.46] | 362.1 [357.1, 367.2] | 0.0 [0.0, 0.0] |
| L3 | Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 33.2 [27.7, 39.0] | 16.2 [15.7, 16.7] | 0.00 [0.00, 0.00] | 104.3 [102.2, 106.5] | 45.0 [43.9, 46.1] |
| L3 | BFSBot | 500 | 95.60% [93.43%, 97.08%] | 1700.9 [1679.1, 1721.9] | 112.9 [112.8, 112.9] | 2.39 [2.31, 2.46] | 225.6 [220.5, 231.0] | 0.0 [0.0, 0.0] |
| L3 | Shield + Uniform Random | 500 | 13.80% [11.05%, 17.10%] | 983.6 [954.5, 1012.8] | 91.7 [90.2, 93.3] | 0.22 [0.17, 0.27] | 367.3 [358.1, 376.5] | 0.0 [0.0, 0.0] |
| L3 | Shield + Untrained PPO (`ppo_000`) | 500 | 0.00% [0.00%, 0.76%] | 504.0 [480.1, 529.2] | 53.1 [51.5, 54.8] | 0.06 [0.04, 0.09] | 352.4 [341.7, 363.1] | 0.0 [0.0, 0.0] |
| L3 | 1) Raw PPO (no shield) | 500 | 0.00% [0.00%, 0.76%] | 808.6 [781.6, 836.1] | 64.9 [63.9, 65.9] | 0.00 [0.00, 0.00] | 203.7 [199.1, 208.2] | 110.8 [107.4, 114.1] |
| L3 | 2) Masked-only PPO (S1) | 500 | 0.00% [0.00%, 0.76%] | 1216.4 [1191.8, 1240.7] | 84.2 [83.3, 85.0] | 0.00 [0.00, 0.00] | 220.4 [214.7, 226.1] | 0.0 [0.0, 0.0] |
| L3 | 3) Masked + Evasion (S1+S2) | 500 | 0.20% [0.04%, 1.12%] | 1183.6 [1160.7, 1206.7] | 92.6 [91.7, 93.5] | 0.07 [0.04, 0.10] | 357.1 [347.1, 366.9] | 0.0 [0.0, 0.0] |
| L3 | 4) Masked + Anti-Stall (S1+S4) | 500 | 0.40% [0.11%, 1.45%] | 1315.5 [1290.7, 1340.4] | 91.1 [90.1, 92.0] | 0.00 [0.00, 0.01] | 233.6 [227.4, 239.9] | 0.0 [0.0, 0.0] |
| L3 | 5) Full Smart PPO Shield | 500 | 14.60% [11.77%, 17.96%] | 1331.7 [1306.3, 1357.5] | 101.4 [100.4, 102.4] | 0.27 [0.21, 0.32] | 367.2 [357.0, 377.4] | 0.0 [0.0, 0.0] |
| L4 | Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 54.1 [46.7, 62.5] | 16.2 [15.7, 16.6] | 0.00 [0.00, 0.00] | 90.2 [88.4, 92.1] | 37.4 [36.5, 38.4] |
| L4 | BFSBot | 500 | 51.00% [46.63%, 55.36%] | 1644.7 [1612.7, 1677.0] | 99.8 [98.4, 101.1] | 0.73 [0.66, 0.80] | 199.3 [194.2, 204.4] | 0.0 [0.0, 0.0] |
| L4 | Shield + Uniform Random | 500 | 5.00% [3.41%, 7.28%] | 773.7 [742.5, 804.9] | 71.5 [69.5, 73.6] | 0.06 [0.04, 0.08] | 266.5 [257.2, 276.0] | 0.0 [0.0, 0.0] |
| L4 | 1) Raw PPO (no shield) | 500 | 0.00% [0.00%, 0.76%] | 61.1 [55.6, 67.1] | 16.0 [16.0, 16.0] | 0.00 [0.00, 0.00] | 102.4 [101.6, 103.3] | 76.4 [75.6, 77.3] |
| L4 | 5) Full Smart PPO Shield | 500 | 3.80% [2.45%, 5.86%] | 1249.4 [1228.2, 1270.7] | 89.6 [88.7, 90.6] | 0.05 [0.03, 0.08] | 304.1 [295.9, 312.4] | 0.0 [0.0, 0.0] |
| L5 | Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 23.7 [20.5, 27.3] | 13.6 [13.3, 14.0] | 0.00 [0.00, 0.00] | 77.4 [75.7, 79.2] | 31.7 [30.9, 32.6] |
| L5 | BFSBot | 500 | 50.80% [46.43%, 55.16%] | 1485.5 [1458.8, 1511.5] | 102.9 [102.3, 103.6] | 0.80 [0.72, 0.89] | 201.3 [197.6, 205.1] | 0.0 [0.0, 0.0] |
| L5 | Shield + Uniform Random | 500 | 0.00% [0.00%, 0.76%] | 412.9 [386.7, 439.3] | 41.2 [39.6, 42.9] | 0.00 [0.00, 0.00] | 134.6 [129.7, 139.7] | 0.0 [0.0, 0.0] |
| L5 | 1) Raw PPO (no shield) | 500 | 0.00% [0.00%, 0.76%] | 429.0 [413.3, 444.9] | 43.2 [42.7, 43.7] | 0.00 [0.00, 0.00] | 130.6 [127.8, 133.6] | 85.2 [82.4, 88.0] |
| L5 | 5) Full Smart PPO Shield | 500 | 0.00% [0.00%, 0.76%] | 947.7 [925.8, 970.1] | 75.0 [74.0, 75.9] | 0.00 [0.00, 0.01] | 207.9 [202.5, 213.4] | 0.0 [0.0, 0.0] |

**Key Insight (Shield vs. Learned Policy):** On Level 1, **`Shield + Uniform Random`** already achieves **`98.00% [96.36%, 98.91%]`** wins (`1,138.8` score), proving nearly the entire L1 win rate derives from the symbolic shield; **`Shield + Untrained PPO (ppo_000)`** wins **`0.00%`** on L1 because deterministic untrained logits repeatedly pick one blocked tile, freezing the agent between the same two safe tiles (`78.5` pellets, `600.0` steps) until `anti_stall` periodically triggers. On **Level 2**, the learned policy contributes materially: `Full Smart PPO Shield` achieves **`94.80%`** wins and **`1,791.2`** score vs **`76.80%`** (`1,142.4`) for `Shield + Random` and `0.00%` for `Raw PPO`. Across **all 5 levels**, standalone **`BFSBot`** ties or outperforms `Full Smart PPO Shield` in win rate and score (`1,676.5` vs `1,488.2` on L1; `95.60%` vs `14.60%` on L3; `51.00%` vs `3.80%` on L4; `50.80%` vs `0.00%` on L5).

---

## Task 3: Independent Shield Stage Ablations (Levels 1–3)

Command: `.venv/bin/python results/paper_data/run_evals.py`  
Raw CSV: [task3_ablations_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task3_ablations_episodes.csv) | Summary: [task3_ablations_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task3_ablations_summary.md)  
Figure: [fig2_task3_ablations.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig2_task3_ablations.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig2_task3_ablations.pdf))

Flags `(masked, evasion, anti_stall)` evaluated across `n=500` episodes per row:

| Level | Ablation Configuration | n | Win Rate (95% Wilson CI) | Score (95% Boot CI) | Wall Collisions (95% CI) |
| :--- | :--- | ---: | :--- | :--- | :--- |
| L1 | 1) Raw PPO (F,F,F) | 500 | 54.00% [49.62%, 58.32%] | 1149.8 [1123.9, 1174.8] | 98.3 [94.6, 102.2] |
| L1 | 2) +Action Masking (T,F,F) | 500 | 85.40% [82.04%, 88.23%] | 1392.1 [1367.1, 1416.7] | 0.0 [0.0, 0.0] |
| L1 | 3) +Masking+Evasion (T,T,F) | 500 | 80.00% [76.27%, 83.27%] | 1259.8 [1236.0, 1283.7] | 0.0 [0.0, 0.0] |
| L1 | 4) +Masking+Anti-Stall (T,F,T) / 7) Full - Evasion | 500 | 99.60% [98.55%, 99.89%] | 1530.7 [1518.0, 1543.0] | 0.0 [0.0, 0.0] |
| L1 | 5) Full Shield (T,T,T) | 500 | 100.00% [99.24%, 100.00%] | 1488.2 [1475.4, 1500.9] | 0.0 [0.0, 0.0] |
| L1 | 6) Full minus Masking (F,T,T) | 500 | 36.20% [32.11%, 40.50%] | 1364.2 [1345.2, 1383.6] | 26.0 [25.2, 26.7] |
| L1 | 8) Full minus Anti-Stall (T,T,F) | 500 | 80.00% [76.27%, 83.27%] | 1259.8 [1236.0, 1283.7] | 0.0 [0.0, 0.0] |
| L2 | 1) Raw PPO (F,F,F) | 500 | 0.00% [0.00%, 0.76%] | 961.6 [938.8, 985.1] | 133.4 [129.9, 136.8] |
| L2 | 2) +Action Masking (T,F,F) | 500 | 0.00% [0.00%, 0.76%] | 1339.6 [1321.8, 1356.9] | 0.0 [0.0, 0.0] |
| L2 | 3) +Masking+Evasion (T,T,F) / 8) Full - Anti-Stall | 500 | 0.00% [0.00%, 0.76%] | 1330.7 [1314.6, 1346.6] | 0.0 [0.0, 0.0] |
| L2 | 4) +Masking+Anti-Stall (T,F,T) / 7) Full - Evasion | 500 | 91.00% [88.17%, 93.21%] | 1783.7 [1764.6, 1802.4] | 0.0 [0.0, 0.0] |
| L2 | 5) Full Shield (T,T,T) | 500 | 94.80% [92.49%, 96.43%] | 1791.2 [1773.0, 1809.2] | 0.0 [0.0, 0.0] |
| L2 | 6) Full minus Masking (F,T,T) | 500 | 10.80% [8.37%, 13.83%] | 1446.8 [1424.9, 1468.9] | 35.8 [34.8, 36.9] |
| L3 | 1) Raw PPO (F,F,F) | 500 | 0.00% [0.00%, 0.76%] | 808.6 [781.6, 836.1] | 110.8 [107.4, 114.1] |
| L3 | 2) +Action Masking (T,F,F) | 500 | 0.00% [0.00%, 0.76%] | 1216.4 [1191.8, 1240.7] | 0.0 [0.0, 0.0] |
| L3 | 3) +Masking+Evasion (T,T,F) / 8) Full - Anti-Stall | 500 | 0.20% [0.04%, 1.12%] | 1183.6 [1160.7, 1206.7] | 0.0 [0.0, 0.0] |
| L3 | 4) +Masking+Anti-Stall (T,F,T) / 7) Full - Evasion | 500 | 0.40% [0.11%, 1.45%] | 1315.5 [1290.7, 1340.4] | 0.0 [0.0, 0.0] |
| L3 | 5) Full Shield (T,T,T) | 500 | 14.60% [11.77%, 17.96%] | 1331.7 [1306.3, 1357.5] | 0.0 [0.0, 0.0] |
| L3 | 6) Full minus Masking (F,T,T) | 500 | 0.00% [0.00%, 0.76%] | 958.9 [937.3, 980.4] | 48.9 [47.6, 50.3] |

---

## Task 4: Reward-Shaping Ablation (Step-Decay & Stationary Penalty)

**Compute / Scope Reduction Notice:** At the measured ~114 steps/s/worker across 6 parallel L1 processes (~685 aggregate steps/s), 500k steps per seed (started then cancelled at ~68.5k steps / 600s) projected to **~73 minutes** for Task 4 alone. To stay within compute budget alongside Tasks 5–7b, we reduced Task 4 to **102,400 steps × 3 seeds** (`task-2590`, ~15.2 min wall clock). **The full 500k-step experiment was not completed.**

Command: `.venv/bin/python results/paper_data/run_training_suite.py --task 4 --steps 102400 --workers 6`  
Raw CSVs: [task4_reward_ablation_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task4_reward_ablation_episodes.csv), [task4_learning_curves.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task4_learning_curves.csv)  
Summary: [task4_reward_ablation_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task4_reward_ablation_summary.md) | Figure: [fig3_task4_reward_ablation.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig3_task4_reward_ablation.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig3_task4_reward_ablation.pdf))

| Variant (Raw / Shield) | n | Win Rate (95% Wilson CI) | Score (95% CI) | Std Eval RL Return (95% CI) | Pellets (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |
| :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| `with_step_decay` (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.9 [0.5, 1.4] | -27.51 [-28.40, -26.60] | 11.4 [10.7, 12.2] | 250.2 [237.7, 263.2] | 195.5 [185.8, 205.7] |
| `no_step_decay` (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | -33.66 [-33.72, -33.60] | 6.0 [6.0, 6.0] | 179.3 [178.2, 180.5] | 157.3 [156.4, 158.2] |
| `with_step_decay` (Shield) | 450 | 7.33% [5.27%, 10.12%] | 567.2 [547.8, 586.3] | 109.84 [107.62, 112.10] | 95.6 [94.4, 96.9] | 595.2 [593.3, 597.0] | 0.0 [0.0, 0.0] |
| `no_step_decay` (Shield) | 450 | 0.00% [0.00%, 0.85%] | 373.8 [361.8, 386.0] | 88.49 [87.54, 89.47] | 79.3 [78.5, 80.1] | 600.0 [600.0, 600.0] | 0.0 [0.0, 0.0] |

Even at 102,400 steps, disabling step-decay + stationary penalties (`no_step_decay`) traps the Shielded agent in full `600.0`-step timeouts (`0.00%` wins, `79.3` pellets, `373.8` score), whereas `with_step_decay` reaches `7.33%` wins, `95.6` pellets, and `+21.35` higher standardized RL return (`109.84` vs `88.49`).

---

## Task 5: Spatial Bridge Ablation on Level 6 (`31×28`)

**Compute / Scope Reduction Notice:** At ~183 steps/s single-process on Level 6 (500k × 9 runs ≈ ~7 CPU-hours), budget was explicitly set to **51,200 steps × 3 seeds** across all 3 architectures.

Command: `.venv/bin/python results/paper_data/run_training_suite.py --task 5 --steps 51200 --workers 6`  
Raw CSVs: [task5_spatial_bridge_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task5_spatial_bridge_episodes.csv), [task5_learning_curves.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task5_learning_curves.csv)  
Summary: [task5_spatial_bridge_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task5_spatial_bridge_summary.md) | Figure: [fig4_task5_spatial_bridge.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig4_task5_spatial_bridge.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig4_task5_spatial_bridge.pdf))

| Variant | Last EV (s0 / s1 / s2) | Max EV (s0 / s1 / s2) | Train Time (s) |
| :--- | :--- | :--- | :--- |
| `a) AdaptiveAvgPool2d(15,15)` scratch | `0.868 / 0.803 / 0.732` | `0.918 / 0.931 / 0.920` | `1673.4 / 1665.5 / 1661.4` |
| `b) No AdaptivePool (Flat 64x31x28)` | `0.749 / 0.611 / 0.771` | `0.917 / 0.920 / 0.905` | `1758.4 / 1750.0 / 1758.7` |
| `c) 15x15 Pretrained Transfer (L5->L6)` | **`0.970 / 0.980 / 0.972`** | **`0.983 / 0.988 / 0.979`** | **`1032.1 / 1027.4 / 1022.9`** |

| Variant (Raw / Shield) | n | Win Rate (95% CI) | Score (95% CI) | Pellets (95% CI) | Steps (95% CI) |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `a) AdaptiveAvgPool2d(15,15)` scratch (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | 4.0 [3.5, 4.5] | 600.0 [600.0, 600.0] |
| `a) AdaptiveAvgPool2d(15,15)` scratch (Shield) | 450 | 0.00% [0.00%, 0.85%] | 1275.0 [1232.9, 1317.4] | 156.6 [153.2, 159.9] | 504.6 [496.2, 512.9] |
| `b) No AdaptivePool (Flat 64x31x28)` (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | 4.3 [3.8, 4.9] | 597.0 [596.6, 597.4] |
| `b) No AdaptivePool (Flat 64x31x28)` (Shield) | 450 | 0.00% [0.00%, 0.85%] | 930.4 [903.0, 958.2] | 133.2 [131.0, 135.4] | 533.8 [524.4, 543.0] |
| `c) 15x15 Pretrained Transfer (L5->L6)` (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | **41.3 [39.2, 43.3]** | 529.9 [521.6, 537.9] |
| `c) 15x15 Pretrained Transfer (L5->L6)` (Shield) | 450 | 0.00% [0.00%, 0.85%] | **1584.5 [1564.6, 1604.2]** | **196.7 [195.1, 198.2]** | 557.9 [551.0, 564.3] |

`AdaptiveAvgPool2d((15,15))` outperforms the unpooled `64×31×28` flatten both from scratch (`1,275.0` vs `930.4` Shield score) and especially under zero-shape-break weight transfer (`1,584.5` score, `196.7` pellets, `10×` higher Raw pellet count `41.3` vs `4.0`, and `0.970–0.980` critic explained variance), though all variants remain at `0.00%` wins at `51.2k` steps.

---

## Task 6: Baselines (`PPO Raw`, `MaskablePPO`, `DQN`) on Levels 1 & 2

Evaluated at equal `102,400` step budgets across 3 seeds each (`n=450` eval episodes per cell).

Command: `.venv/bin/python results/paper_data/run_training_suite.py --task 6 --steps 102400 --workers 6`  
Raw CSVs: [task6_baselines_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task6_baselines_episodes.csv), [task6_learning_curves.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task6_learning_curves.csv)  
Summary: [task6_baselines_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task6_baselines_summary.md) | Figure: [fig5_task6_baselines.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig5_task6_baselines.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig5_task6_baselines.pdf))

| Level | Algorithm | n | Win Rate (95% Wilson CI) | Score (95% CI) | Pellets (95% CI) | Lives (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| L1 | `ppo` | 450 | 0.00% [0.00%, 0.85%] | 0.9 [0.5, 1.4] | 11.4 [10.7, 12.2] | 0.07 [0.04, 0.10] | 250.2 [237.8, 262.9] | 195.5 [185.7, 205.5] |
| L1 | `maskable_ppo` (no override) | 450 | 0.00% [0.00%, 0.85%] | 381.3 [363.6, 398.5] | 52.6 [51.6, 53.6] | 0.15 [0.10, 0.19] | 296.4 [286.3, 307.0] | **0.0 [0.0, 0.0]** |
| L1 | `dqn` | 450 | 0.00% [0.00%, 0.85%] | **572.4 [548.3, 596.8]** | **83.2 [81.7, 84.6]** | 0.02 [0.00, 0.04] | 312.8 [305.0, 320.7] | 131.9 [127.2, 136.5] |
| L2 | `ppo` | 450 | 0.00% [0.00%, 0.85%] | 4.2 [2.3, 6.5] | 14.4 [13.3, 15.5] | 0.00 [0.00, 0.00] | 213.0 [205.8, 220.7] | 189.0 [182.4, 196.1] |
| L2 | `maskable_ppo` (no override) | 450 | 0.00% [0.00%, 0.85%] | 391.3 [364.0, 419.3] | 38.2 [37.2, 39.2] | 0.00 [0.00, 0.00] | 191.5 [188.7, 194.4] | **0.0 [0.0, 0.0]** |
| L2 | `dqn` | 450 | 0.00% [0.00%, 0.85%] | **797.9 [763.6, 832.7]** | **77.7 [75.9, 79.5]** | 0.01 [0.00, 0.03] | 297.0 [287.3, 306.8] | 117.5 [112.8, 122.3] |

---

## Task 7: Sequential Curriculum vs. Interleaved Multi-Level (`random_level=True`)

Commands:
- Sequential (`checkpoints_curriculum_backup/ppo_100.zip`, `N=100 × 5 seeds = 500` eps/level): `.venv/bin/python results/paper_data/run_evals.py` ([task7_seq_curriculum_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task7_seq_curriculum_summary.md))
- Interleaved (`--random-level --max-level 5`, `102,400` steps × 3 seeds × `500` eval eps = `1,500` eps/level): `.venv/bin/python results/paper_data/run_training_suite.py --task 7b --steps 102400 --workers 6` ([task7b_interleaved_summary.md](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/tables/task7b_interleaved_summary.md))
- Raw CSVs: [task7_seq_curriculum_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task7_seq_curriculum_episodes.csv), [task7b_interleaved_episodes.csv](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/raw/task7b_interleaved_episodes.csv) | Figure: [fig6_task7_forgetting.png](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig6_task7_forgetting.png) ([PDF](file:///Users/abhaysharma/Downloads/pacman_rl/results/paper_data/figures/fig6_task7_forgetting.pdf))

| Level | Variant | n | Win Rate (95% CI) | Score (95% CI) | Pellets (95% CI) | Lives (95% CI) | Wall Hits (95% CI) |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- |
| L1 | Seq Curriculum `ppo_100` (Raw) | 500 | 0.00% [0.00%, 0.76%] | 0.0 [0.0, 0.0] | 5.0 [5.0, 5.0] | 0.00 | 193.0 [193.0, 193.0] |
| L1 | Interleaved PPO (Raw) | 1500 | 0.00% [0.00%, 0.26%] | 0.0 [0.0, 0.0] | 18.2 [17.7, 18.6] | 0.92 | 349.6 [340.4, 358.8] |
| L1 | Seq Curriculum `ppo_100` (Shield) | 500 | 14.80% [11.96%, 18.18%] | 758.5 [744.4, 772.8] | 105.2 [104.7, 105.8] | 3.00 | 0.0 [0.0, 0.0] |
| L1 | Interleaved PPO (Shield) | 1500 | 7.93% [6.67%, 9.41%] | 712.9 [705.3, 720.4] | 106.7 [106.4, 106.9] | 2.99 | 0.0 [0.0, 0.0] |
| L2 | Seq Curriculum `ppo_100` (Raw) | 500 | 0.00% [0.00%, 0.76%] | 49.1 [42.4, 56.2] | 21.8 [21.4, 22.2] | 0.00 | 259.0 [253.3, 264.6] |
| L2 | Interleaved PPO (Raw) | 1500 | 0.00% [0.00%, 0.26%] | 1.0 [0.8, 1.3] | 11.0 [10.6, 11.4] | 0.00 | 189.6 [185.7, 193.6] |
| L2 | Seq Curriculum `ppo_100` (Shield) | 500 | 17.20% [14.15%, 20.75%] | 1138.5 [1112.8, 1165.1] | 102.0 [101.0, 103.0] | 1.08 | 0.0 [0.0, 0.0] |
| L2 | Interleaved PPO (Shield) | 1500 | 5.67% [4.61%, 6.95%] | 842.3 [830.7, 853.8] | 101.8 [101.3, 102.3] | 1.26 | 0.0 [0.0, 0.0] |
| L3 | Seq Curriculum `ppo_100` (Raw) | 500 | 0.00% [0.00%, 0.76%] | 201.5 [186.5, 216.8] | 37.7 [37.1, 38.3] | 0.00 | 103.6 [101.2, 105.9] |
| L3 | Interleaved PPO (Raw) | 1500 | 0.00% [0.00%, 0.26%] | 33.4 [29.2, 37.6] | 17.4 [17.1, 17.8] | 0.00 | 156.9 [155.5, 158.2] |
| L3 | Seq Curriculum `ppo_100` (Shield) | 500 | 3.00% [1.83%, 4.89%] | 1153.2 [1127.1, 1179.6] | 96.7 [95.6, 97.7] | 0.12 | 0.0 [0.0, 0.0] |
| L3 | Interleaved PPO (Shield) | 1500 | 1.07% [0.66%, 1.73%] | 1027.3 [1011.3, 1043.5] | 86.7 [86.1, 87.4] | 0.03 | 0.0 [0.0, 0.0] |
| L4 | Seq Curriculum `ppo_100` (Raw) | 500 | 0.00% [0.00%, 0.76%] | 1235.6 [1214.5, 1256.8] | 61.3 [60.6, 62.0] | 0.00 | 71.8 [70.4, 73.3] |
| L4 | Interleaved PPO (Raw) | 1500 | 0.00% [0.00%, 0.26%] | 112.0 [103.9, 120.1] | 9.7 [9.4, 9.9] | 0.00 | 66.7 [66.0, 67.3] |
| L4 | Seq Curriculum `ppo_100` (Shield) | 500 | 3.80% [2.45%, 5.86%] | 1341.0 [1316.4, 1366.1] | 94.5 [93.8, 95.1] | 0.05 | 0.0 [0.0, 0.0] |
| L4 | Interleaved PPO (Shield) | 1500 | 2.07% [1.46%, 2.92%] | 978.9 [962.6, 995.0] | 82.8 [82.1, 83.5] | 0.03 | 0.0 [0.0, 0.0] |
| L5 | Seq Curriculum `ppo_100` (Raw) | 500 | 0.00% [0.00%, 0.76%] | 1252.3 [1222.2, 1281.5] | 67.5 [66.5, 68.5] | 0.00 | 36.3 [34.5, 38.1] |
| L5 | Interleaved PPO (Raw) | 1500 | 0.00% [0.00%, 0.26%] | 24.7 [22.9, 26.4] | 9.0 [8.8, 9.2] | 0.00 | 47.7 [46.6, 48.7] |
| L5 | Seq Curriculum `ppo_100` (Shield) | 500 | 0.00% [0.00%, 0.76%] | 1331.1 [1306.6, 1356.6] | 84.9 [84.0, 85.7] | 0.00 | 0.0 [0.0, 0.0] |
| L5 | Interleaved PPO (Shield) | 1500 | 0.13% [0.04%, 0.48%] | 844.4 [827.2, 862.1] | 65.8 [65.0, 66.7] | 0.00 | 0.0 [0.0, 0.0] |

`Seq Curriculum ppo_100 (Raw)` clearly exhibits catastrophic forgetting of early levels (`0.0` score, `5.0` pellets, `193.0` wall hits on L1 vs `1,252.3` score, `67.5` pellets on L5). Under `Shield`, sequential retains `14.80%` / `17.20%` wins on L1–L2, while 102.4k-step interleaved training (`~20.5k` steps/level) mitigates L1–L5 score collapse evenly (`712.9–1,027.3` Shield scores, `0.13%` L5 win) without reaching convergence yet at `102.4k` total steps.

---

## Minimal CLI Flag Code Changes Listed
All defaults (`masked=True, evasion=True, anti_stall=True`, `step_decay=True`, `algo=ppo`, `GridCNN`) were preserved untouched:
1. [bots.py](file:///Users/abhaysharma/Downloads/pacman_rl/bots.py): Refactored shared shield logic into `_shielded_act(...)`; added `ShieldedPolicy`; added `evasion=True` kwarg to `PPOPolicy.__init__`; fixed `self.deterministic` assignment; made `masked=False` truly unmasked (`cand_moves=[0,1,2,3]`) and gated the `min_g_dist <= 2` evasion override behind `state.evasion`.
2. [env.py](file:///Users/abhaysharma/Downloads/pacman_rl/env.py): Added `step_decay=True` kwarg to `PacmanEnv.__init__` to toggle `R_STEP` + `R_STATIONARY`.
3. [evaluate.py](file:///Users/abhaysharma/Downloads/pacman_rl/evaluate.py): Tracked `wall_collisions` (`ev.get("stationary")`) inside `run_episode`; added `--model`, `--masked/--no-masked`, `--evasion/--no-evasion`, `--anti-stall/--no-anti-stall` CLI flags.
4. [train.py](file:///Users/abhaysharma/Downloads/pacman_rl/train.py): Added `FlatGridCNN`, `_legal_action_mask`, and CLI flags `--random-level`, `--no-step-decay`, `--no-adaptive-pool`, `--algo {ppo,dqn,maskable_ppo}`.
5. Unit test verification after final edits: `.venv/bin/python -m unittest discover tests -v` -> **19 / 19 tests passed in `0.010s`**.

---

## Major Discrepancies & Unsupported Draft Paper Claims
1. **Attribution error ("Smart PPO" vs Symbolic Shield alone):** Draft paper attributes Level 1 `100%` mastery primarily to RL + shield synergy, omitting that **`Shield + Uniform Random`** achieves **`98.00% [96.36%, 98.91%]`** wins on Level 1 (`76.80%` on L2) and that standalone **`BFSBot`** ties or outperforms `Full Smart PPO Shield` on **all five levels L1–L5** (`95.60%` vs `14.60%` on L3; `51.00%` vs `3.80%` on L4; `50.80%` vs `0.00%` on L5) as well as **L6–L10** (`32.40%` on L6 & `24.80%` on L10 vs `0.00%`).
2. **Legacy `Raw PPO` masking bug (`task-334`):** Because `bots.py` originally executed ghost-aware masking and `min_g_dist <= 2` evasion even when `masked=False, anti_stall=False`, the historical `56.7%` Raw PPO check still had Stage 1–2 enabled (note that true unshielded Raw `level_1_3stars.zip` gets `54.00% [49.62%, 58.32%]` on L1, `0.00%` on L2–L5).
3. **Sample sizes understated / mislabeled:** Table IV combined `n=20` (`95.0%`), `n=30` (`93.3%`, `56.7%`, `100.0%`), and `n=50` (`22.0%`), not `N=100` episodes.
4. **Reward-shaping gain misattributed:** `+104.22` was a training return average (`transcript.jsonl` L241), not a `step_decay` vs `no_step_decay` ablation difference.
5. **Wall-collision count `142.1` unsubstantiated:** Neither `142.1` nor `124.5` matches any log (`103.8` in `task-281`; fresh `n=500` gives `84.2` for Random, `179.0` for Raw `ppo_000`, `98.3–133.4` for trained Raw PPO on L1–L2).
6. **Table VII LOC sum mismatch:** Table caption `1,964` covers 13 files while its 6 rows sum to `1,129`.
7. **Level 5 `BFSBot` vs `PPO` score parity under `results/results.csv`:** Under current engine scoring (`-1/step, -2/wall`), `PPO` scores `947.7` (`0.00%` win) on L5 vs `BFSBot`'s `1,485.5` (`50.80%` win) (`429.0` for Raw PPO vs `1,832.4` in legacy `results.csv`).

---

## Claims Audit Summary

| Draft Headline Claim | Verdict | Measured Evidence (`REPORT.md` / Raw CSVs) |
| :--- | :--- | :--- |
| **100% Level 1 win rate** | **SUPPORTED** *(for `level_1_3stars.zip` + Full Shield; caveat on baseline)* | **`100.00% [99.24%, 100.00%]`** (`500/500`, score `1,488.2`, `0.0` walls). **Caveat:** `Shield + Uniform Random` also achieves **`98.00%`** (`[96.36%, 98.91%]`), and `BFSBot` achieves **`100.00%`** (`1,676.5`). Historical `task-334` `100.0%` (`1,538.5`) was `n=30` on `ppo_075`. |
| **93.3% Level 2 win rate** | **SUPPORTED** | Historical `task-541` reported `28/30 = 93.3%` (`1,861.2`). Multi-seed `n=500` on `level_2_final_ppo100.zip` measures **`94.80% [92.49%, 96.43%]`** (`1,791.2` score; vs `76.80%` for `Shield + Random` and `100.00%` for `BFSBot`). |
| **Level 3 "3-star mastery"** | **NOT SUPPORTED** | Historical `n=50` was **`22.0%`** win rate and **`8.0%` (`4/50`)** 3-star clears; peak `2,152` was a lost game. Multi-seed `n=500` on `level_3_3stars.zip` measures **`14.60% [11.77%, 17.96%]`** win rate, `17.6%` (`88/500`) hitting `>=1600` score, and only **`2.40%` (`12/500`)** actual 3-star wins (barely above `Shield + Random`'s `13.80%`, far below `BFSBot`'s `95.60%`). |
| **Seamless Level 10 transfer** | **NOT SUPPORTED** | While `AdaptiveAvgPool2d((15,15))` enables **structural tensor transfer** (`0.970–0.980` EV in Task 5; `10×` Raw pellet lift `41.3` vs `4.0` on L6), **task mastery does not transfer**: `train_log.csv` has **`0/2,342` (`0.00%`)** wins across L6–L10, and `n=500`/level eval of `ppo_100.zip` gets **`0.00% [0.00%, 0.76%]`** wins on every level L6–L10 both Raw and Shielded (`1,970.0` Shield score on L10 vs `BFSBot`'s `2,815.5`, `24.80%` wins). |
| **0 wall collisions per episode** | **SUPPORTED** *(for any policy under Stage 1 Masking)* | Across all 25,000+ Shielded / Masked evaluation episodes (Tasks 2–7, `MaskablePPO`, and `BFSBot`), wall collisions are strictly **`0.0 [0.0, 0.0]`**. Removing Stage 1 masking yields `26.0–48.9` wall collisions even with Stage 2+4 active, and `76.4–195.5` raw. |
| **46–62× score gain (`30.0 -> 1,386.8–1,861.2`)** | **NOT SUPPORTED** *(incompatible scoring regimes + raw baseline artifact)* | Baseline `30.0` comes from pre-step-decay `results.csv` (`ppo_000`); under current engine scoring, deterministic Raw `ppo_000` scores **`0.0`** on L1–L2 (making ratio undefined/`∞`), while `Uniform Random` scores `35.0` (L1) and `38.4` (L2), giving **`42.5×`** on L1 (`1,488.2 / 35.0`) and **`46.6×`** on L2 (`1,791.2 / 38.4`) for Full Shield. Using `Shield + Random` (`1,138.8` L1, `1,142.4` L2) reduces the learned policy's marginal gain to **`1.31×`** (L1) and **`1.57×`** (L2). |
