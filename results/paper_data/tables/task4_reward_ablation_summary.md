# Task 4: Step-Decay & Stationary Penalty Ablation (Level 1, 102400 steps x 3 seeds)

Command: `/Users/abhaysharma/Downloads/pacman_rl/.venv/bin/python results/paper_data/run_training_suite.py --task 4 --steps 102400`

| Condition | Train Seed | Train Eps | Last-50 Mean Return | Train Time (s) |
| :--- | ---: | ---: | ---: | ---: |
| with_step_decay | 0 | 432 | 2.54 | 913.1 |
| with_step_decay | 1 | 426 | 4.65 | 912.7 |
| with_step_decay | 2 | 450 | 18.58 | 912.3 |
| no_step_decay | 0 | 448 | 21.34 | 911.8 |
| no_step_decay | 1 | 453 | 23.08 | 915.4 |
| no_step_decay | 2 | 450 | 27.12 | 913.3 |

| Variant (Raw / Shield) | n | Win Rate (95% Wilson CI) | Score (95% CI) | Eval RL Return (95% CI) | Pellets (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |
| :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |
| with_step_decay (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.9 [0.5, 1.4] | -27.51 [-28.40, -26.60] | 11.4 [10.7, 12.2] | 250.2 [237.7, 263.2] | 195.5 [185.8, 205.7] |
| no_step_decay (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | -33.66 [-33.72, -33.60] | 6.0 [6.0, 6.0] | 179.3 [178.2, 180.5] | 157.3 [156.4, 158.2] |
| with_step_decay (Shield) | 450 | 7.33% [5.27%, 10.12%] | 567.2 [547.8, 586.3] | 109.84 [107.62, 112.10] | 95.6 [94.4, 96.9] | 595.2 [593.3, 597.0] | 0.0 [0.0, 0.0] |
| no_step_decay (Shield) | 450 | 0.00% [0.00%, 0.85%] | 373.8 [361.8, 386.0] | 88.49 [87.54, 89.47] | 79.3 [78.5, 80.1] | 600.0 [600.0, 600.0] | 0.0 [0.0, 0.0] |
