"""Gap evaluations for Task 1/2/6 audit: Raw Untrained PPO (L1) and ppo_100.zip / BFSBot on Levels 6-10."""
import csv
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from bots import BFSBot, PPOPolicy, RandomPolicy, ShieldedPolicy
from evaluate import run_episode
from levels import get_level

OUT_DIR = os.path.join("results", "paper_data")
RAW_DIR = os.path.join(OUT_DIR, "raw")
TABLE_DIR = os.path.join(OUT_DIR, "tables")
os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(TABLE_DIR, exist_ok=True)

SEEDS = [1000, 2000, 3000, 4000, 5000]
EPISODES_PER_SEED = 100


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


def _worker(job):
    import torch
    torch.set_num_threads(1)
    agent_label, kind, ckpt_path, kwargs, level_id = job
    cfg = get_level(level_id)

    cached_ppo = None
    if kind == "ppo":
        cached_ppo = PPOPolicy(ckpt_path, **kwargs)

    rows = []
    t0 = time.perf_counter()
    for base_seed in SEEDS:
        for ep in range(EPISODES_PER_SEED):
            ep_seed = base_seed + ep
            if kind == "random":
                pol = RandomPolicy(seed=ep_seed)
            elif kind == "bfs":
                pol = BFSBot()
            elif kind == "shield_random":
                pol = ShieldedPolicy(RandomPolicy(seed=ep_seed), masked=True, evasion=True, anti_stall=True, name="shield_random")
            elif kind == "ppo":
                cached_ppo.recent_pos.clear()
                cached_ppo.steps_since_pellet = 0
                cached_ppo.last_pellets = 0
                pol = cached_ppo
            else:
                raise ValueError(kind)

            res = run_episode(pol, cfg, seed=ep_seed)
            rows.append({
                "agent": agent_label,
                "level": level_id,
                "seed": base_seed,
                "episode": ep,
                "score": res["score"],
                "win": res["won"],
                "pellets": res["pellets"],
                "lives_left": res["lives"],
                "steps": res["steps"],
                "wall_collisions": res["wall_collisions"],
                "stars": res["stars"],
            })
    dt = time.perf_counter() - t0
    return agent_label, level_id, rows, dt


def main():
    jobs = [
        ("Raw Untrained PPO (ppo_000)", "ppo", "checkpoints/ppo_000.zip", dict(masked=False, evasion=False, anti_stall=False, deterministic=True), 1),
        ("Raw Untrained PPO (ppo_000)", "ppo", "checkpoints/ppo_000.zip", dict(masked=False, evasion=False, anti_stall=False, deterministic=True), 2),
    ]
    for lv in [6, 7, 8, 9, 10]:
        jobs.append(("Uniform Random", "random", None, {}, lv))
        jobs.append(("BFSBot (alone)", "bfs", None, {}, lv))
        jobs.append(("Shield + Random", "shield_random", None, {}, lv))
        jobs.append(("Raw PPO (ppo_100)", "ppo", "checkpoints/ppo_100.zip", dict(masked=False, evasion=False, anti_stall=False, deterministic=True), lv))
        jobs.append(("Smart PPO Shield (ppo_100)", "ppo", "checkpoints/ppo_100.zip", dict(masked=True, evasion=True, anti_stall=True, deterministic=True), lv))

    all_rows = []
    t_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_worker, j) for j in jobs]
        for fut in as_completed(futs):
            agent_label, lv, rows, dt = fut.result()
            all_rows.extend(rows)
            wins = sum(r["win"] for r in rows)
            avg_s = sum(r["score"] for r in rows) / len(rows)
            print(f"[done] L{lv} | {agent_label:28s} | win={wins}/{len(rows)} ({100*wins/len(rows):.1f}%) | avg_score={avg_s:.1f} | {dt:.1f}s", flush=True)

    csv_path = os.path.join(RAW_DIR, "task1_6to10_and_raw_ppo000_episodes.csv")
    fields = ["agent", "level", "seed", "episode", "score", "win", "pellets", "lives_left", "steps", "wall_collisions", "stars"]
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(all_rows)

    # Summarize Markdown
    order = [
        (1, "Raw Untrained PPO (ppo_000)"),
        (2, "Raw Untrained PPO (ppo_000)"),
    ]
    for lv in [6, 7, 8, 9, 10]:
        for ag in ["Uniform Random", "BFSBot (alone)", "Shield + Random", "Raw PPO (ppo_100)", "Smart PPO Shield (ppo_100)"]:
            order.append((lv, ag))

    by_key = {}
    for r in all_rows:
        by_key.setdefault((r["level"], r["agent"]), []).append(r)

    lines = [
        "### Gap Audit: Raw Untrained PPO (L1-L2) and Level 6-10 Evaluation (N=100 x 5 seeds = 500)",
        "Command: `.venv/bin/python results/paper_data/eval_misc.py`",
        "",
        "| Level | Agent | n | Win Rate (Wilson 95% CI) | Score Mean [95% CI] | Peak Score | Pellets Mean [95% CI] | Lives Mean [95% CI] | Steps Mean [95% CI] | Wall Collisions [95% CI] | Stars Mean | >=3* |",
        "|---:|---|---:|---|---|---:|---|---|---|---|---:|---:|",
    ]
    for lv, ag in order:
        rs = by_key[(lv, ag)]
        n = len(rs)
        wins = sum(r["win"] for r in rs)
        wp, wlo, whi = wilson_ci(wins, n)
        sc = bootstrap_ci([r["score"] for r in rs])
        pk = max(r["score"] for r in rs)
        pl = bootstrap_ci([r["pellets"] for r in rs])
        lv_c = bootstrap_ci([r["lives_left"] for r in rs])
        st = bootstrap_ci([r["steps"] for r in rs])
        wc = bootstrap_ci([r["wall_collisions"] for r in rs])
        stars_m = float(np.mean([r["stars"] for r in rs]))
        stars3 = sum(1 for r in rs if r["stars"] >= 3)
        lines.append(
            f"| L{lv} | {ag} | {n} | {100*wp:.2f}% [{100*wlo:.2f}%, {100*whi:.2f}%] | "
            f"{sc[0]:.1f} [{sc[1]:.1f}, {sc[2]:.1f}] | {pk} | "
            f"{pl[0]:.1f} [{pl[1]:.1f}, {pl[2]:.1f}] | "
            f"{lv_c[0]:.2f} [{lv_c[1]:.2f}, {lv_c[2]:.2f}] | "
            f"{st[0]:.1f} [{st[1]:.1f}, {st[2]:.1f}] | "
            f"{wc[0]:.1f} [{wc[1]:.1f}, {wc[2]:.1f}] | {stars_m:.2f} | {stars3} |"
        )
    md_path = os.path.join(TABLE_DIR, "task1_6to10_and_raw_ppo000_summary.md")
    with open(md_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Done in {time.perf_counter()-t_start:.1f}s -> {md_path}")


if __name__ == "__main__":
    main()
