"""Reproducible multi-seed training & evaluation runner for Tasks 4, 5, 6, and 7b."""
import argparse
import csv
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from bots import BFSBot, PPOPolicy, RandomPolicy
from evaluate import run_episode
from levels import get_level

OUT_DIR = os.path.join("results", "paper_data")
RAW_DIR = os.path.join(OUT_DIR, "raw")
TABLE_DIR = os.path.join(OUT_DIR, "tables")
EXP_DIR = os.path.join(OUT_DIR, "experiments")
os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(TABLE_DIR, exist_ok=True)
os.makedirs(EXP_DIR, exist_ok=True)

TRAIN_SEEDS = [0, 1, 2]
EVAL_SEEDS = [1000, 2000, 3000]
EVAL_EPS_PER_SEED = 50  # 150 eval episodes per trained seed (450 per condition)


def wilson_ci(wins, n, z=1.959963984540054):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = wins / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) / n) + (z * z / (4.0 * n * n)))
    return p, max(0.0, center - half), min(1.0, center + half)


def bootstrap_ci(values, n_resamples=10_000, seed=42):
    arr = np.asarray(values, dtype=float)
    mean = float(np.mean(arr))
    if len(arr) <= 1 or np.all(arr == arr[0]):
        return mean, mean, mean
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_resamples, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return mean, float(lo), float(hi)


def _run_train_cmd(tag, cmd):
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    t0 = time.perf_counter()
    res = subprocess.run(cmd, capture_output=True, text=True, env=env)
    dt = time.perf_counter() - t0
    if res.returncode != 0:
        raise RuntimeError(f"[{tag}] failed ({res.returncode}):\n{res.stderr[-1000:]}")
    return tag, dt, res.stdout


def _eval_trained_model(task_name, variant_name, algo, ckpt_path, eval_levels, train_seed, use_shield=False,
                        eval_seeds=None, eval_eps=None):
    import torch
    torch.set_num_threads(1)
    from engine import PacmanGame
    from observation import make_observation

    seeds = eval_seeds if eval_seeds is not None else EVAL_SEEDS
    n_eps = eval_eps if eval_eps is not None else EVAL_EPS_PER_SEED

    if algo == "ppo":
        from bots import PPOPolicy
        pol = PPOPolicy(ckpt_path, masked=use_shield, evasion=use_shield, anti_stall=use_shield)
    elif algo == "dqn":
        from stable_baselines3 import DQN
        m = DQN.load(ckpt_path, device="cpu")
        class DQNPol:
            def act(self, game):
                a, _ = m.predict(make_observation(game), deterministic=True)
                return int(a)
        pol = DQNPol()
    elif algo == "maskable_ppo":
        from sb3_contrib import MaskablePPO
        m = MaskablePPO.load(ckpt_path, device="cpu")
        class MPPO:
            def act(self, game):
                mask = [False, False, False, False]
                for lm in game.legal_moves(game.pacman):
                    mask[lm] = True
                if not any(mask):
                    mask = [True, True, True, True]
                a, _ = m.predict(make_observation(game), action_masks=np.array(mask), deterministic=True)
                return int(a)
        pol = MPPO()
    else:
        raise ValueError(algo)

    rows = []
    for lv in eval_levels:
        cfg = get_level(lv)
        for es in seeds:
            for ep in range(n_eps):
                if hasattr(pol, "recent_pos"):
                    pol.recent_pos.clear()
                    pol.steps_since_pellet = 0
                    pol.last_pellets = 0
                g = PacmanGame(cfg, seed=es + ep)
                walls = 0
                rl_return = 0.0
                while not g.done:
                    ev = g.step(pol.act(g))
                    if ev.get("stationary"):
                        walls += 1
                    rl_return += (-0.01 + (-0.05 if ev.get("stationary") else 0.0)
                                  + 1.0 * ev["pellets"] + 5.0 * ev["power"]
                                  + 10.0 * ev["ghosts_eaten"]
                                  + (-10.0 if ev["died"] else 0.0) + (50.0 if ev["won"] else 0.0))
                rows.append({
                    "task": task_name,
                    "variant": variant_name,
                    "train_seed": train_seed,
                    "level": lv,
                    "eval_seed": es,
                    "episode": ep,
                    "score": g.score,
                    "rl_return": round(rl_return, 4),
                    "win": int(g.won),
                    "pellets": g.pellets_total - g.pellets_left,
                    "lives_left": g.lives,
                    "steps": g.steps,
                    "wall_collisions": walls,
                })
    return rows


def _extract_tb_exp_var(res_dir):
    import glob
    try:
        from tensorboard.backend.event_processing import event_accumulator
        ev_dirs = sorted(glob.glob(os.path.join(res_dir, "tensorboard", "*")))
        if not ev_dirs:
            return None, None
        ea = event_accumulator.EventAccumulator(ev_dirs[-1])
        ea.Reload()
        tags = ea.Tags().get("scalars", [])
        if "train/explained_variance" in tags:
            vals = [e.value for e in ea.Scalars("train/explained_variance")]
            return float(vals[-1]), float(max(vals))
    except Exception:
        pass
    return None, None


def _eval_job_star(job):
    return _eval_trained_model(*job)


def run_eval_batch(jobs, max_workers=6):
    rows = []
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(_eval_job_star, j) for j in jobs]
        for fut in as_completed(futs):
            res_rows = fut.result()
            rows.extend(res_rows)
            if res_rows:
                print(f"[eval done] {res_rows[0]['task']} | {res_rows[0]['variant']} | s{res_rows[0]['train_seed']} ({len(res_rows)} eps)", flush=True)
    return rows


def run_batch(jobs, max_workers=4):
    timings = {}
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(_run_train_cmd, tag, cmd): tag for tag, cmd in jobs}
        for fut in as_completed(futs):
            tag, dt, out = fut.result()
            timings[tag] = dt
            print(f"[train done] {tag} in {dt:.1f}s", flush=True)
    return timings


def save_rows_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["4", "5", "6", "7b", "all"], required=True)
    ap.add_argument("--steps", type=int, default=200_000)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()

    py = sys.executable

    if args.task in ("4", "all"):
        print(f"=== TASK 4: Reward-shaping ablation on Level 1 ({args.steps} steps, 3 seeds each) ===", flush=True)
        jobs = []
        for variant, extra in [("with_step_decay", []), ("no_step_decay", ["--no-step-decay"])]:
            for s in TRAIN_SEEDS:
                ck = os.path.join(EXP_DIR, f"t4_{variant}_s{s}", "ckpt")
                rs = os.path.join(EXP_DIR, f"t4_{variant}_s{s}", "res")
                cmd = [py, "train.py", "--level", "1", "--timesteps", str(args.steps), "--seed", str(s),
                       "--ckpt-dir", ck, "--results-dir", rs] + extra
                jobs.append((f"t4|{variant}|{s}", cmd))
        timings = run_batch(jobs, max_workers=args.workers)
        eval_rows = []
        curve_rows = []
        train_stats = []
        for variant in ["with_step_decay", "no_step_decay"]:
            for s in TRAIN_SEEDS:
                ck = os.path.join(EXP_DIR, f"t4_{variant}_s{s}", "ckpt", "ppo_100.zip")
                rs = os.path.join(EXP_DIR, f"t4_{variant}_s{s}", "res", "train_log.csv")
                with open(rs) as f:
                    tr = list(csv.DictReader(f))
                for row in tr:
                    curve_rows.append({"variant": variant, "train_seed": s, "timesteps": row["timesteps"],
                                       "reward": row["reward"], "score": row["score"], "length": row["length"]})
                tail = tr[-50:] if len(tr) >= 50 else tr
                mean_ret_tail = float(np.mean([float(x["reward"]) for x in tail]))
                train_stats.append((variant, s, len(tr), mean_ret_tail, timings[f"t4|{variant}|{s}"]))
                eval_rows.extend(_eval_trained_model("task4", f"{variant} (Raw)", "ppo", ck, [1], s, use_shield=False))
                eval_rows.extend(_eval_trained_model("task4", f"{variant} (Shield)", "ppo", ck, [1], s, use_shield=True))
        save_rows_csv(os.path.join(RAW_DIR, "task4_reward_ablation_episodes.csv"), eval_rows)
        save_rows_csv(os.path.join(RAW_DIR, "task4_learning_curves.csv"), curve_rows)
        with open(os.path.join(TABLE_DIR, "task4_reward_ablation_summary.md"), "w") as f:
            f.write(f"# Task 4: Step-Decay & Stationary Penalty Ablation (Level 1, {args.steps} steps x 3 seeds)\n\n")
            f.write(f"Command: `{py} results/paper_data/run_training_suite.py --task 4 --steps {args.steps}`\n\n")
            f.write("| Condition | Train Seed | Train Eps | Last-50 Mean Return | Train Time (s) |\n| :--- | ---: | ---: | ---: | ---: |\n")
            for v, s, ne, mr, dt in train_stats:
                f.write(f"| {v} | {s} | {ne} | {mr:.2f} | {dt:.1f} |\n")
            f.write("\n| Variant (Raw / Shield) | n | Win Rate (95% Wilson CI) | Score (95% CI) | Eval RL Return (95% CI) | Pellets (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |\n")
            f.write("| :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |\n")
            for vname in ["with_step_decay (Raw)", "no_step_decay (Raw)", "with_step_decay (Shield)", "no_step_decay (Shield)"]:
                sub = [r for r in eval_rows if r["variant"] == vname]
                wp, wlo, whi = wilson_ci(sum(r["win"] for r in sub), len(sub))
                scm, slo, shi = bootstrap_ci([r["score"] for r in sub])
                rm, rlo, rhi = bootstrap_ci([r["rl_return"] for r in sub])
                pm, plo, phi = bootstrap_ci([r["pellets"] for r in sub])
                stm, stlo, sthi = bootstrap_ci([r["steps"] for r in sub])
                wm, wmlo, wmhi = bootstrap_ci([r["wall_collisions"] for r in sub])
                f.write(f"| {vname} | {len(sub)} | {100*wp:.2f}% [{100*wlo:.2f}%, {100*whi:.2f}%] | {scm:.1f} [{slo:.1f}, {shi:.1f}] | {rm:.2f} [{rlo:.2f}, {rhi:.2f}] | {pm:.1f} [{plo:.1f}, {phi:.1f}] | {stm:.1f} [{stlo:.1f}, {sthi:.1f}] | {wm:.1f} [{wmlo:.1f}, {wmhi:.1f}] |\n")

    if args.task in ("5", "all"):
        print(f"=== TASK 5: Spatial bridge ablation on Level 6 (31x28, {args.steps} steps, 3 seeds each) ===", flush=True)
        configs = [
            ("a) AdaptiveAvgPool2d(15,15) scratch", []),
            ("b) No AdaptivePool (Flat 64x31x28)", ["--no-adaptive-pool"]),
            ("c) 15x15 Pretrained Transfer (L5->L6)", ["--resume", "checkpoints/level_5_final.zip"]),
        ]
        jobs = []
        for cname, extra in configs:
            slug = cname[0]
            for s in TRAIN_SEEDS:
                ck = os.path.join(EXP_DIR, f"t5_{slug}_s{s}", "ckpt")
                rs = os.path.join(EXP_DIR, f"t5_{slug}_s{s}", "res")
                cmd = [py, "train.py", "--level", "6", "--timesteps", str(args.steps), "--seed", str(s),
                       "--ckpt-dir", ck, "--results-dir", rs] + extra
                jobs.append((f"t5|{cname}|{s}", cmd))
        timings = run_batch(jobs, max_workers=args.workers)
        eval_rows = []
        curve_rows = []
        ev_meta = []
        for cname, _ in configs:
            slug = cname[0]
            for s in TRAIN_SEEDS:
                ck = os.path.join(EXP_DIR, f"t5_{slug}_s{s}", "ckpt", "ppo_100.zip")
                rs_dir = os.path.join(EXP_DIR, f"t5_{slug}_s{s}", "res")
                last_ev, max_ev = _extract_tb_exp_var(rs_dir)
                ev_meta.append((cname, s, last_ev, max_ev, timings[f"t5|{cname}|{s}"]))
                with open(os.path.join(rs_dir, "train_log.csv")) as f:
                    for row in csv.DictReader(f):
                        curve_rows.append({"variant": cname, "train_seed": s, "timesteps": row["timesteps"],
                                           "reward": row["reward"], "score": row["score"], "length": row["length"]})
                eval_rows.extend(_eval_trained_model("task5", f"{cname} (Raw)", "ppo", ck, [6], s, use_shield=False))
                eval_rows.extend(_eval_trained_model("task5", f"{cname} (Shield)", "ppo", ck, [6], s, use_shield=True))
        save_rows_csv(os.path.join(RAW_DIR, "task5_spatial_bridge_episodes.csv"), eval_rows)
        save_rows_csv(os.path.join(RAW_DIR, "task5_learning_curves.csv"), curve_rows)
        with open(os.path.join(TABLE_DIR, "task5_spatial_bridge_summary.md"), "w") as f:
            f.write(f"# Task 5: Spatial Bridge Ablation on Level 6 (31x28, {args.steps} steps x 3 seeds)\n\n")
            f.write(f"Command: `{py} results/paper_data/run_training_suite.py --task 5 --steps {args.steps}`\n\n")
            f.write("| Variant | Seed | Last Exp Var | Max Exp Var | Train Time (s) |\n| :--- | ---: | ---: | ---: | ---: |\n")
            for c, s, lev, mev, dt in ev_meta:
                f.write(f"| {c} | {s} | {lev if lev is not None else 'N/A'} | {mev if mev is not None else 'N/A'} | {dt:.1f} |\n")
            f.write("\n| Variant (Raw / Shield) | n | Win Rate (95% CI) | Score (95% CI) | Pellets (95% CI) | Steps (95% CI) |\n")
            f.write("| :--- | ---: | :--- | :--- | :--- | :--- |\n")
            for cname, _ in configs:
                for mode in ["Raw", "Shield"]:
                    vname = f"{cname} ({mode})"
                    sub = [r for r in eval_rows if r["variant"] == vname]
                    wp, wlo, whi = wilson_ci(sum(r["win"] for r in sub), len(sub))
                    scm, slo, shi = bootstrap_ci([r["score"] for r in sub])
                    pm, plo, phi = bootstrap_ci([r["pellets"] for r in sub])
                    stm, stlo, sthi = bootstrap_ci([r["steps"] for r in sub])
                    f.write(f"| {vname} | {len(sub)} | {100*wp:.2f}% [{100*wlo:.2f}%, {100*whi:.2f}%] | {scm:.1f} [{slo:.1f}, {shi:.1f}] | {pm:.1f} [{plo:.1f}, {phi:.1f}] | {stm:.1f} [{stlo:.1f}, {sthi:.1f}] |\n")

    if args.task in ("6", "all"):
        print(f"=== TASK 6: Baselines PPO (Raw), MaskablePPO & DQN on L1 & L2 ({args.steps} steps, 3 seeds each) ===", flush=True)
        jobs = []
        algos = ["ppo", "maskable_ppo", "dqn"]
        for algo in algos:
            for lv in [1, 2]:
                for s in TRAIN_SEEDS:
                    ck = os.path.join(EXP_DIR, f"t6_{algo}_L{lv}_s{s}", "ckpt")
                    rs = os.path.join(EXP_DIR, f"t6_{algo}_L{lv}_s{s}", "res")
                    cmd = [py, "train.py", "--algo", algo, "--level", str(lv), "--timesteps", str(args.steps),
                           "--seed", str(s), "--ckpt-dir", ck, "--results-dir", rs]
                    jobs.append((f"t6|{algo}|L{lv}|{s}", cmd))
        timings = run_batch(jobs, max_workers=args.workers)
        eval_jobs = []
        curve_rows = []
        for algo in algos:
            for lv in [1, 2]:
                for s in TRAIN_SEEDS:
                    ck = os.path.join(EXP_DIR, f"t6_{algo}_L{lv}_s{s}", "ckpt", "ppo_100.zip")
                    rs_csv = os.path.join(EXP_DIR, f"t6_{algo}_L{lv}_s{s}", "res", "train_log.csv")
                    with open(rs_csv) as f:
                        for row in csv.DictReader(f):
                            curve_rows.append({"algo": algo, "level": lv, "train_seed": s,
                                               "timesteps": row["timesteps"], "reward": row["reward"],
                                               "score": row["score"], "length": row["length"]})
                    eval_jobs.append(("task6", algo, algo, ck, [lv], s, False, EVAL_SEEDS, EVAL_EPS_PER_SEED))
        eval_rows = run_eval_batch(eval_jobs, max_workers=args.workers)
        save_rows_csv(os.path.join(RAW_DIR, "task6_baselines_episodes.csv"), eval_rows)
        save_rows_csv(os.path.join(RAW_DIR, "task6_learning_curves.csv"), curve_rows)
        with open(os.path.join(TABLE_DIR, "task6_baselines_summary.md"), "w") as f:
            f.write(f"# Task 6: Baselines (PPO Raw, MaskablePPO without symbolic override, DQN) on L1 & L2 ({args.steps} steps x 3 seeds)\n\n")
            f.write(f"Command: `{py} results/paper_data/run_training_suite.py --task 6 --steps {args.steps}`\n\n")
            f.write("| Level | Algorithm | n | Win Rate (95% Wilson CI) | Score (95% CI) | Pellets (95% CI) | Lives (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |\n")
            f.write("| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |\n")
            for lv in [1, 2]:
                for algo in algos:
                    sub = [r for r in eval_rows if r["level"] == lv and r["variant"] == algo]
                    wp, wlo, whi = wilson_ci(sum(r["win"] for r in sub), len(sub))
                    scm, slo, shi = bootstrap_ci([r["score"] for r in sub])
                    pm, plo, phi = bootstrap_ci([r["pellets"] for r in sub])
                    lm, llo, lhi = bootstrap_ci([r["lives_left"] for r in sub])
                    stm, stlo, sthi = bootstrap_ci([r["steps"] for r in sub])
                    wm, wmlo, wmhi = bootstrap_ci([r["wall_collisions"] for r in sub])
                    f.write(f"| L{lv} | {algo} | {len(sub)} | {100*wp:.2f}% [{100*wlo:.2f}%, {100*whi:.2f}%] | {scm:.1f} [{slo:.1f}, {shi:.1f}] | {pm:.1f} [{plo:.1f}, {phi:.1f}] | {lm:.2f} [{llo:.2f}, {lhi:.2f}] | {stm:.1f} [{stlo:.1f}, {sthi:.1f}] | {wm:.1f} [{wmlo:.1f}, {wmhi:.1f}] |\n")

    if args.task in ("7b", "all"):
        t7_seeds = [1000, 2000, 3000, 4000, 5000]
        t7_eps = 100  # 500 eval episodes per trained seed (1,500 across 3 seeds), matching Task 7a
        print(f"=== TASK 7b: Interleaved random_level=True PPO training on L1-L5 ({args.steps} steps, 3 seeds) ===", flush=True)
        jobs = []
        for s in TRAIN_SEEDS:
            ck = os.path.join(EXP_DIR, f"t7_interleaved_s{s}", "ckpt")
            rs = os.path.join(EXP_DIR, f"t7_interleaved_s{s}", "res")
            cmd = [py, "train.py", "--random-level", "--max-level", "5", "--timesteps", str(args.steps),
                   "--seed", str(s), "--ckpt-dir", ck, "--results-dir", rs]
            jobs.append((f"t7|{s}", cmd))
        timings = run_batch(jobs, max_workers=args.workers)
        eval_jobs = []
        curve_rows = []
        for s in TRAIN_SEEDS:
            ck = os.path.join(EXP_DIR, f"t7_interleaved_s{s}", "ckpt", "ppo_100.zip")
            rs_csv = os.path.join(EXP_DIR, f"t7_interleaved_s{s}", "res", "train_log.csv")
            with open(rs_csv) as f:
                for row in csv.DictReader(f):
                    curve_rows.append({"train_seed": s, "level": row["level"], "timesteps": row["timesteps"],
                                       "reward": row["reward"], "score": row["score"], "length": row["length"]})
            eval_jobs.append(("task7b", "Interleaved PPO (Raw)", "ppo", ck, [1, 2, 3, 4, 5], s, False, t7_seeds, t7_eps))
            eval_jobs.append(("task7b", "Interleaved PPO (Shield)", "ppo", ck, [1, 2, 3, 4, 5], s, True, t7_seeds, t7_eps))
        eval_rows = run_eval_batch(eval_jobs, max_workers=args.workers)
        save_rows_csv(os.path.join(RAW_DIR, "task7b_interleaved_episodes.csv"), eval_rows)
        save_rows_csv(os.path.join(RAW_DIR, "task7b_learning_curves.csv"), curve_rows)
        with open(os.path.join(TABLE_DIR, "task7b_interleaved_summary.md"), "w") as f:
            f.write(f"# Task 7b: Interleaved Multi-Level PPO (random_level=True, max_level=5, {args.steps} steps x 3 seeds)\n\n")
            f.write(f"Command: `{py} results/paper_data/run_training_suite.py --task 7b --steps {args.steps}`\n\n")
            f.write("| Level | Variant | n | Win Rate (95% Wilson CI) | Score (95% CI) | Pellets (95% CI) | Lives (95% CI) | Steps (95% CI) | Wall Hits (95% CI) |\n")
            f.write("| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |\n")
            for lv in [1, 2, 3, 4, 5]:
                for vname in ["Interleaved PPO (Raw)", "Interleaved PPO (Shield)"]:
                    sub = [r for r in eval_rows if r["level"] == lv and r["variant"] == vname]
                    wp, wlo, whi = wilson_ci(sum(r["win"] for r in sub), len(sub))
                    scm, slo, shi = bootstrap_ci([r["score"] for r in sub])
                    pm, plo, phi = bootstrap_ci([r["pellets"] for r in sub])
                    lm, llo, lhi = bootstrap_ci([r["lives_left"] for r in sub])
                    stm, stlo, sthi = bootstrap_ci([r["steps"] for r in sub])
                    wm, wmlo, wmhi = bootstrap_ci([r["wall_collisions"] for r in sub])
                    f.write(f"| L{lv} | {vname} | {len(sub)} | {100*wp:.2f}% [{100*wlo:.2f}%, {100*whi:.2f}%] | {scm:.1f} [{slo:.1f}, {shi:.1f}] | {pm:.1f} [{plo:.1f}, {phi:.1f}] | {lm:.2f} [{llo:.2f}, {lhi:.2f}] | {stm:.1f} [{stlo:.1f}, {sthi:.1f}] | {wm:.1f} [{wmlo:.1f}, {wmhi:.1f}] |\n")


if __name__ == "__main__":
    main()
