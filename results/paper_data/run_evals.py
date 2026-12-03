"""Multi-seed evaluation & shield ablation harness for Tasks 2, 3, and 7 (part A)."""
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

BEST_CKPTS = {
    1: "checkpoints/level_1_3stars.zip",
    2: "checkpoints/level_2_final_ppo100.zip",
    3: "checkpoints/level_3_3stars.zip",
    4: "checkpoints/level_5_final.zip",
    5: "checkpoints/level_5_final.zip",
}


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
    task_group, agent_label, kind, ckpt_path, kwargs, level_id = job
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
                # Reset per-episode stateful counters cleanly
                cached_ppo.recent_pos.clear()
                cached_ppo.steps_since_pellet = 0
                cached_ppo.last_pellets = 0
                pol = cached_ppo
            else:
                raise ValueError(kind)

            res = run_episode(pol, cfg, seed=ep_seed)
            rows.append({
                "group": task_group,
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
    print(f"[done] L{level_id} {agent_label:30s} ({len(rows)} eps in {dt:.1f}s)", flush=True)
    return rows


def summarize_and_save(rows, raw_csv_path, summary_md_path, title, include_all_metrics=True):
    fields = ["group", "agent", "level", "seed", "episode", "score", "win", "pellets", "lives_left", "steps", "wall_collisions", "stars"]
    with open(raw_csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    groups = {}
    order = []
    for r in rows:
        k = (r["level"], r["agent"])
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(r)

    summary_rows = []
    for (lv, ag) in order:
        rs = groups[(lv, ag)]
        n = len(rs)
        wins = sum(r["win"] for r in rs)
        wp, wlo, whi = wilson_ci(wins, n)
        sc_m, sc_lo, sc_hi = bootstrap_ci([r["score"] for r in rs])
        pel_m, pel_lo, pel_hi = bootstrap_ci([r["pellets"] for r in rs])
        liv_m, liv_lo, liv_hi = bootstrap_ci([r["lives_left"] for r in rs])
        stp_m, stp_lo, stp_hi = bootstrap_ci([r["steps"] for r in rs])
        wal_m, wal_lo, wal_hi = bootstrap_ci([r["wall_collisions"] for r in rs])
        summary_rows.append({
            "level": lv, "agent": ag, "n": n,
            "win_rate": wp, "win_lo": wlo, "win_hi": whi,
            "score": sc_m, "score_lo": sc_lo, "score_hi": sc_hi,
            "pellets": pel_m, "pellets_lo": pel_lo, "pellets_hi": pel_hi,
            "lives": liv_m, "lives_lo": liv_lo, "lives_hi": liv_hi,
            "steps": stp_m, "steps_lo": stp_lo, "steps_hi": stp_hi,
            "walls": wal_m, "walls_lo": wal_lo, "walls_hi": wal_hi,
        })

    with open(summary_md_path, "w") as f:
        f.write(f"# {title}\n\n")
        f.write(f"Command: `.venv/bin/python results/paper_data/run_evals.py`\n\n")
        if include_all_metrics:
            f.write("| Level | Agent | n | Win Rate (95% Wilson CI) | Score (95% Boot CI) | Pellets (95% CI) | Lives Left (95% CI) | Steps (95% CI) | Wall Collisions (95% CI) |\n")
            f.write("| :--- | :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |\n")
            for s in summary_rows:
                f.write(
                    f"| L{s['level']} | {s['agent']} | {s['n']} | "
                    f"{100*s['win_rate']:.2f}% [{100*s['win_lo']:.2f}%, {100*s['win_hi']:.2f}%] | "
                    f"{s['score']:.1f} [{s['score_lo']:.1f}, {s['score_hi']:.1f}] | "
                    f"{s['pellets']:.1f} [{s['pellets_lo']:.1f}, {s['pellets_hi']:.1f}] | "
                    f"{s['lives']:.2f} [{s['lives_lo']:.2f}, {s['lives_hi']:.2f}] | "
                    f"{s['steps']:.1f} [{s['steps_lo']:.1f}, {s['steps_hi']:.1f}] | "
                    f"{s['walls']:.1f} [{s['walls_lo']:.1f}, {s['walls_hi']:.1f}] |\n"
                )
        else:
            f.write("| Level | Ablation Configuration | n | Win Rate (95% Wilson CI) | Score (95% Boot CI) | Wall Collisions (95% CI) |\n")
            f.write("| :--- | :--- | ---: | :--- | :--- | :--- |\n")
            for s in summary_rows:
                f.write(
                    f"| L{s['level']} | {s['agent']} | {s['n']} | "
                    f"{100*s['win_rate']:.2f}% [{100*s['win_lo']:.2f}%, {100*s['win_hi']:.2f}%] | "
                    f"{s['score']:.1f} [{s['score_lo']:.1f}, {s['score_hi']:.1f}] | "
                    f"{s['walls']:.1f} [{s['walls_lo']:.1f}, {s['walls_hi']:.1f}] |\n"
                )
    return summary_rows


def main():
    jobs = []
    # Task 2 & 3 on Levels 1, 2, 3 (plus Task 2 baselines/full on L4, L5)
    for lv in [1, 2, 3]:
        ckpt = BEST_CKPTS[lv]
        jobs.append(("task2", "Uniform Random", "random", None, {}, lv))
        jobs.append(("task2", "BFSBot", "bfs", None, {}, lv))
        jobs.append(("task2", "Shield + Uniform Random", "shield_random", None, {}, lv))
        jobs.append(("task2", "Shield + Untrained PPO (ppo_000)", "ppo", "checkpoints/ppo_000.zip", dict(masked=True, evasion=True, anti_stall=True), lv))
        jobs.append(("task2_3", "1) Raw PPO (no shield)", "ppo", ckpt, dict(masked=False, evasion=False, anti_stall=False), lv))
        jobs.append(("task2_3", "2) Masked-only PPO (S1)", "ppo", ckpt, dict(masked=True, evasion=False, anti_stall=False), lv))
        jobs.append(("task2_3", "3) Masked + Evasion (S1+S2)", "ppo", ckpt, dict(masked=True, evasion=True, anti_stall=False), lv))
        jobs.append(("task2_3", "4) Masked + Anti-Stall (S1+S4)", "ppo", ckpt, dict(masked=True, evasion=False, anti_stall=True), lv))
        jobs.append(("task2_3", "5) Full Smart PPO Shield", "ppo", ckpt, dict(masked=True, evasion=True, anti_stall=True), lv))
        jobs.append(("task3", "6) Full Shield minus Masking", "ppo", ckpt, dict(masked=False, evasion=True, anti_stall=True), lv))

    # Also run Levels 4 and 5 core agents (Random, BFSBot, Shield+Random, Raw PPO, Full Smart PPO)
    for lv in [4, 5]:
        ckpt = BEST_CKPTS[lv]
        jobs.append(("task2_l45", "Uniform Random", "random", None, {}, lv))
        jobs.append(("task2_l45", "BFSBot", "bfs", None, {}, lv))
        jobs.append(("task2_l45", "Shield + Uniform Random", "shield_random", None, {}, lv))
        jobs.append(("task2_l45", "1) Raw PPO (no shield)", "ppo", ckpt, dict(masked=False, evasion=False, anti_stall=False), lv))
        jobs.append(("task2_l45", "5) Full Smart PPO Shield", "ppo", ckpt, dict(masked=True, evasion=True, anti_stall=True), lv))

    # Task 7a: Sequential curriculum checkpoint (checkpoints_curriculum_backup/ppo_100.zip) on Levels 1..5
    for lv in [1, 2, 3, 4, 5]:
        jobs.append(("task7_seq", "Seq Curriculum ppo_100 (Raw)", "ppo", "checkpoints_curriculum_backup/ppo_100.zip", dict(masked=False, evasion=False, anti_stall=False), lv))
        jobs.append(("task7_seq", "Seq Curriculum ppo_100 (Shield)", "ppo", "checkpoints_curriculum_backup/ppo_100.zip", dict(masked=True, evasion=True, anti_stall=True), lv))

    all_rows = []
    t_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_worker, j) for j in jobs]
        for fut in as_completed(futs):
            all_rows.extend(fut.result())

    print(f"All eval jobs completed in {time.perf_counter() - t_start:.1f}s ({len(all_rows)} episodes).")

    # Split cleanly into Task 2, Task 3, and Task 7 tables preserving canonical order
    job_order_t2 = [
        "Uniform Random", "BFSBot", "Shield + Uniform Random", "Shield + Untrained PPO (ppo_000)",
        "1) Raw PPO (no shield)", "2) Masked-only PPO (S1)", "3) Masked + Evasion (S1+S2)",
        "4) Masked + Anti-Stall (S1+S4)", "5) Full Smart PPO Shield"
    ]
    t2_rows = [r for r in all_rows if r["group"] in ("task2", "task2_3", "task2_l45") and r["agent"] in job_order_t2]
    t2_rows.sort(key=lambda r: (r["level"], job_order_t2.index(r["agent"]), r["seed"], r["episode"]))
    summarize_and_save(
        t2_rows,
        os.path.join(RAW_DIR, "task2_multiseed_episodes.csv"),
        os.path.join(TABLE_DIR, "task2_multiseed_summary.md"),
        "Task 2: Multi-Seed Evaluation (5 seeds x 100 episodes = 500 episodes/agent/level)",
        include_all_metrics=True,
    )

    # Task 3: Explicitly map all 8 requested configurations (7 & 8 alias 4 & 3 respectively)
    t3_map = [
        ("1) Raw PPO (F,F,F)", "1) Raw PPO (no shield)"),
        ("2) +Action Masking (T,F,F)", "2) Masked-only PPO (S1)"),
        ("3) +Masking+Evasion (T,T,F)", "3) Masked + Evasion (S1+S2)"),
        ("4) +Masking+Anti-Stall (T,F,T)", "4) Masked + Anti-Stall (S1+S4)"),
        ("5) Full Shield (T,T,T)", "5) Full Smart PPO Shield"),
        ("6) Full minus Masking (F,T,T)", "6) Full Shield minus Masking"),
        ("7) Full minus Evasion (T,F,T)", "4) Masked + Anti-Stall (S1+S4)"),
        ("8) Full minus Anti-Stall (T,T,F)", "3) Masked + Evasion (S1+S2)"),
    ]
    t3_rows = []
    by_lv_ag = {}
    for r in all_rows:
        if r["level"] in (1, 2, 3) and r["group"] in ("task2_3", "task3"):
            by_lv_ag.setdefault((r["level"], r["agent"]), []).append(r)
    for lv in [1, 2, 3]:
        for t3_name, src_name in t3_map:
            for r in sorted(by_lv_ag[(lv, src_name)], key=lambda x: (x["seed"], x["episode"])):
                rc = dict(r)
                rc["group"] = "task3"
                rc["agent"] = t3_name
                t3_rows.append(rc)
    summarize_and_save(
        t3_rows,
        os.path.join(RAW_DIR, "task3_ablations_episodes.csv"),
        os.path.join(TABLE_DIR, "task3_ablations_summary.md"),
        "Task 3: Shield Component Ablations (5 seeds x 100 episodes = 500 episodes/config/level)",
        include_all_metrics=False,
    )

    # Task 7a: Sequential curriculum checkpoint on L1-L5
    t7_order = ["Seq Curriculum ppo_100 (Raw)", "Seq Curriculum ppo_100 (Shield)"]
    t7_rows = [r for r in all_rows if r["group"] == "task7_seq"]
    t7_rows.sort(key=lambda r: (r["level"], t7_order.index(r["agent"]), r["seed"], r["episode"]))
    summarize_and_save(
        t7_rows,
        os.path.join(RAW_DIR, "task7_seq_curriculum_episodes.csv"),
        os.path.join(TABLE_DIR, "task7_seq_curriculum_summary.md"),
        "Task 7a: Sequential Curriculum Checkpoint (checkpoints_curriculum_backup/ppo_100.zip) on L1-L5",
        include_all_metrics=True,
    )


if __name__ == "__main__":
    main()
