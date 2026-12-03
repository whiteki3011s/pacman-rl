# Task 5: Spatial Bridge Ablation on Level 6 (31x28, 51200 steps x 3 seeds)

Command: `/Users/abhaysharma/Downloads/pacman_rl/.venv/bin/python results/paper_data/run_training_suite.py --task 5 --steps 51200`

| Variant | Seed | Last Exp Var | Max Exp Var | Train Time (s) |
| :--- | ---: | ---: | ---: | ---: |
| a) AdaptiveAvgPool2d(15,15) scratch | 0 | 0.868208646774292 | 0.917867124080658 | 1673.4 |
| a) AdaptiveAvgPool2d(15,15) scratch | 1 | 0.8032666444778442 | 0.9305003881454468 | 1665.5 |
| a) AdaptiveAvgPool2d(15,15) scratch | 2 | 0.7320548295974731 | 0.9203721880912781 | 1661.4 |
| b) No AdaptivePool (Flat 64x31x28) | 0 | 0.749076247215271 | 0.9165327548980713 | 1758.4 |
| b) No AdaptivePool (Flat 64x31x28) | 1 | 0.6105992197990417 | 0.9203008413314819 | 1750.0 |
| b) No AdaptivePool (Flat 64x31x28) | 2 | 0.7713587880134583 | 0.9051679372787476 | 1758.7 |
| c) 15x15 Pretrained Transfer (L5->L6) | 0 | 0.9697304368019104 | 0.9831806421279907 | 1032.1 |
| c) 15x15 Pretrained Transfer (L5->L6) | 1 | 0.9803865551948547 | 0.9878884553909302 | 1027.4 |
| c) 15x15 Pretrained Transfer (L5->L6) | 2 | 0.9722018241882324 | 0.9790909290313721 | 1022.9 |

| Variant (Raw / Shield) | n | Win Rate (95% CI) | Score (95% CI) | Pellets (95% CI) | Steps (95% CI) |
| :--- | ---: | :--- | :--- | :--- | :--- |
| a) AdaptiveAvgPool2d(15,15) scratch (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | 4.0 [3.5, 4.5] | 600.0 [600.0, 600.0] |
| a) AdaptiveAvgPool2d(15,15) scratch (Shield) | 450 | 0.00% [0.00%, 0.85%] | 1275.0 [1232.9, 1317.4] | 156.6 [153.2, 159.9] | 504.6 [496.2, 512.9] |
| b) No AdaptivePool (Flat 64x31x28) (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | 4.3 [3.8, 4.9] | 597.0 [596.6, 597.4] |
| b) No AdaptivePool (Flat 64x31x28) (Shield) | 450 | 0.00% [0.00%, 0.85%] | 930.4 [903.0, 958.2] | 133.2 [131.0, 135.4] | 533.8 [524.4, 543.0] |
| c) 15x15 Pretrained Transfer (L5->L6) (Raw) | 450 | 0.00% [0.00%, 0.85%] | 0.0 [0.0, 0.0] | 41.3 [39.2, 43.3] | 529.9 [521.6, 537.9] |
| c) 15x15 Pretrained Transfer (L5->L6) (Shield) | 450 | 0.00% [0.00%, 0.85%] | 1584.5 [1564.6, 1604.2] | 196.7 [195.1, 198.2] | 557.9 [551.0, 564.3] |
