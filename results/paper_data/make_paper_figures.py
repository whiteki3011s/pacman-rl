"""Generate publication Matplotlib figures (PNG + PDF) with 95% CIs directly from raw experiment CSVs."""
import csv
import math
import os
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAW_DIR = os.path.join("results", "paper_data", "raw")
FIG_DIR = os.path.join("results", "paper_data", "figures")
TABLE_DIR = os.path.join("results", "paper_data", "tables")
os.makedirs(FIG_DIR, exist_ok=True)

plt.rcParams.update({
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
    "figure.dpi": 200,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def load_csv(name):
    with open(os.path.join(RAW_DIR, name)) as f:
        return list(csv.DictReader(f))


def wilson_ci(wins, n, z=1.959963984540054):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = wins / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) / n) + (z * z / (4.0 * n * n)))
    return 100.0 * p, 100.0 * max(0.0, center - half), 100.0 * min(1.0, center + half)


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


def bin_curves(rows, key_col, key_vals, max_t, n_bins=20, value_col="reward"):
    """Bin per-episode logs into n_bins timestep intervals per seed, then compute mean & min/max across seeds."""
    edges = np.linspace(0, max_t, n_bins + 1)
    centers = 0.5 * (edges[:-1] + edges[1:]) / 1000.0
    out = {}
    for kv in key_vals:
        seeds = sorted({int(r["train_seed"]) for r in rows if r[key_col] == kv})
        seed_curves = []
        for s in seeds:
            sub = [(float(r["timesteps"]), float(r[value_col])) for r in rows if r[key_col] == kv and int(r["train_seed"]) == s]
            vals = []
            for b in range(n_bins):
                lo, hi = edges[b], edges[b + 1]
                pts = [v for t, v in sub if lo <= t <= hi]
                vals.append(np.mean(pts) if pts else np.nan)
            seed_curves.append(vals)
        mat = np.array(seed_curves, dtype=float)
        mean = np.nanmean(mat, axis=0)
        lo = np.nanmin(mat, axis=0)
        hi = np.nanmax(mat, axis=0)
        out[kv] = (centers, mean, lo, hi)
    return out


def safe_err(val, lo, hi):
    return max(0.0, val - lo), max(0.0, hi - val)


def save_fig(fig, stem):
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, f"{stem}.{ext}"), bbox_inches="tight")
    plt.close(fig)


def plot_task2():
    rows = load_csv("task2_multiseed_episodes.csv")
    agents = [
        ("Uniform Random", "Random", "#7f8c8d"),
        ("BFSBot", "BFSBot", "#2980b9"),
        ("Shield + Uniform Random", "Shield+Rand", "#16a085"),
        ("1) Raw PPO (no shield)", "Raw PPO", "#c0392b"),
        ("2) Masked-only PPO (S1)", "Masked PPO", "#e67e22"),
        ("5) Full Smart PPO Shield", "Smart PPO", "#27ae60"),
    ]
    levels = [1, 2, 3, 4, 5]
    x = np.arange(len(levels))
    w = 0.13

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    for i, (ag, lbl, col) in enumerate(agents):
        wm, wlo_err, whi_err = [], [], []
        sm, slo_err, shi_err = [], [], []
        for lv in levels:
            sub = [r for r in rows if r["agent"] == ag and int(r["level"]) == lv]
            p, lo, hi = wilson_ci(sum(int(r["win"]) for r in sub), len(sub))
            e1, e2 = safe_err(p, lo, hi)
            wm.append(p); wlo_err.append(e1); whi_err.append(e2)
            m, s_lo, s_hi = bootstrap_ci([float(r["score"]) for r in sub])
            se1, se2 = safe_err(m, s_lo, s_hi)
            sm.append(m); slo_err.append(se1); shi_err.append(se2)
        offs = (i - (len(agents) - 1) / 2.0) * w
        ax1.bar(x + offs, wm, w, label=lbl, color=col, yerr=[wlo_err, whi_err], capsize=2, error_kw={"lw": 0.8})
        ax2.bar(x + offs, sm, w, label=lbl, color=col, yerr=[slo_err, shi_err], capsize=2, error_kw={"lw": 0.8})

    ax1.set_xticks(x); ax1.set_xticklabels([f"Level {l}" for l in levels])
    ax1.set_ylabel("Win Rate (%)"); ax1.set_ylim(0, 108)
    ax1.set_title("Multi-Seed Win Rate Across Levels 1–5 (n=500/bar, 95% Wilson CI)")
    ax1.grid(axis="y", alpha=0.25)

    ax2.set_xticks(x); ax2.set_xticklabels([f"Level {l}" for l in levels])
    ax2.set_ylabel("Mean Episode Score"); ax2.set_ylim(0, 2150)
    ax2.set_title("Multi-Seed Mean Score Across Levels 1–5 (95% Bootstrap CI)")
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(ncol=3, loc="upper right", frameon=True)
    save_fig(fig, "fig1_task2_agents")


def plot_task3():
    rows = load_csv("task3_ablations_episodes.csv")
    abls = [
        ("1) Raw PPO (F,F,F)", "1. Raw\n(F,F,F)"),
        ("2) +Action Masking (T,F,F)", "2. +Mask\n(T,F,F)"),
        ("3) +Masking+Evasion (T,T,F)", "3. +Evasion\n(T,T,F)"),
        ("4) +Masking+Anti-Stall (T,F,T)", "4. +AntiStall\n(T,F,T)"),
        ("5) Full Shield (T,T,T)", "5. Full\n(T,T,T)"),
        ("6) Full minus Masking (F,T,T)", "6. -Mask\n(F,T,T)"),
    ]
    levels = [1, 2, 3]
    colors = ["#2c3e50", "#e67e22", "#27ae60"]
    x = np.arange(len(abls))
    w = 0.25

    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.0))
    for j, lv in enumerate(levels):
        wm, wlo, whi = [], [], []
        sm, slo, shi = [], [], []
        cm, clo, chi = [], [], []
        for ag, _ in abls:
            sub = [r for r in rows if r["agent"] == ag and int(r["level"]) == lv]
            p, lo, hi = wilson_ci(sum(int(r["win"]) for r in sub), len(sub))
            e1, e2 = safe_err(p, lo, hi)
            wm.append(p); wlo.append(e1); whi.append(e2)
            m, a, b = bootstrap_ci([float(r["score"]) for r in sub])
            se1, se2 = safe_err(m, a, b)
            sm.append(m); slo.append(se1); shi.append(se2)
            wc, ca, cb = bootstrap_ci([float(r["wall_collisions"]) for r in sub])
            ce1, ce2 = safe_err(wc, ca, cb)
            cm.append(wc); clo.append(ce1); chi.append(ce2)
        offs = (j - 1) * w
        axes[0].bar(x + offs, wm, w, label=f"Level {lv}", color=colors[j], yerr=[wlo, whi], capsize=2, error_kw={"lw": 0.8})
        axes[1].bar(x + offs, sm, w, label=f"Level {lv}", color=colors[j], yerr=[slo, shi], capsize=2, error_kw={"lw": 0.8})
        axes[2].bar(x + offs, cm, w, label=f"Level {lv}", color=colors[j], yerr=[clo, chi], capsize=2, error_kw={"lw": 0.8})

    for ax, title, ylab in [
        (axes[0], "Win Rate (% ± 95% CI)", "Win Rate (%)"),
        (axes[1], "Score (Mean ± 95% CI)", "Episode Score"),
        (axes[2], "Wall Collisions/Ep (Mean ± 95% CI)", "Wall Collisions"),
    ]:
        ax.set_xticks(x); ax.set_xticklabels([l for _, l in abls], fontsize=7)
        ax.set_title(title); ax.set_ylabel(ylab); ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylim(0, 108); axes[1].set_ylim(0, 2000)
    axes[0].legend(loc="upper left", frameon=True)
    save_fig(fig, "fig2_task3_ablations")


def plot_task4():
    curves = load_csv("task4_learning_curves.csv")
    eval_rows = load_csv("task4_reward_ablation_episodes.csv")
    binned = bin_curves(curves, "variant", ["with_step_decay", "no_step_decay"], max_t=102400, n_bins=20, value_col="score")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    for key, lbl, col in [("with_step_decay", "With Step-Decay + Wall Penalty", "#27ae60"),
                          ("no_step_decay", "No Step-Decay / Wall Penalty", "#c0392b")]:
        c, m, lo, hi = binned[key]
        ax1.plot(c, m, label=lbl, color=col, lw=2)
        ax1.fill_between(c, lo, hi, color=col, alpha=0.18, label=f"{lbl} (min–max across 3 seeds)")
    ax1.set_xlabel("Training Timesteps (k)"); ax1.set_ylabel("Raw Training Episode Score")
    ax1.set_title("Level 1 Reward-Shaping Learning Curves (102.4k steps, 3 seeds)")
    ax1.grid(alpha=0.25); ax1.legend(loc="upper left", fontsize=7)

    variants = ["with_step_decay (Raw)", "no_step_decay (Raw)", "with_step_decay (Shield)", "no_step_decay (Shield)"]
    short_lbls = ["Decay\n(Raw)", "No Decay\n(Raw)", "Decay\n(Shield)", "No Decay\n(Shield)"]
    cols = ["#7f8c8d", "#bdc3c7", "#27ae60", "#c0392b"]
    means, elo, ehi = [], [], []
    pellets_m = []
    for v in variants:
        sub = [r for r in eval_rows if r["variant"] == v]
        m, lo, hi = bootstrap_ci([float(r["score"]) for r in sub])
        e1, e2 = safe_err(m, lo, hi)
        means.append(m); elo.append(e1); ehi.append(e2)
        pellets_m.append(np.mean([float(r["pellets"]) for r in sub]))

    x = np.arange(len(variants))
    bars = ax2.bar(x, means, color=cols, yerr=[elo, ehi], capsize=3, error_kw={"lw": 1})
    for b, pm in zip(bars, pellets_m):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 18, f"{pm:.1f} dots", ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(x); ax2.set_xticklabels(short_lbls)
    ax2.set_ylabel("Eval Score (95% CI, n=450)"); ax2.set_ylim(0, 680)
    ax2.set_title("Deterministic Eval Score & Pellets (102.4k Budget)")
    ax2.grid(axis="y", alpha=0.25)
    save_fig(fig, "fig3_task4_reward_ablation")


def plot_task5():
    curves = load_csv("task5_learning_curves.csv")
    eval_rows = load_csv("task5_spatial_bridge_episodes.csv")
    variants = [
        ("a) AdaptiveAvgPool2d(15,15) scratch", "a) Pool(15,15) Scratch", "#2980b9"),
        ("b) No AdaptivePool (Flat 64x31x28)", "b) Flat 64x31x28 Scratch", "#c0392b"),
        ("c) 15x15 Pretrained Transfer (L5->L6)", "c) L5->L6 Transfer", "#27ae60"),
    ]
    binned = bin_curves(curves, "variant", [v for v, _, _ in variants], max_t=51200, n_bins=16, value_col="reward")

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.0, 4.0))
    for v, lbl, col in variants:
        c, m, lo, hi = binned[v]
        ax1.plot(c, m, label=lbl, color=col, lw=2)
        ax1.fill_between(c, lo, hi, color=col, alpha=0.18)
    ax1.set_xlabel("Training Timesteps (k)"); ax1.set_ylabel("Mean Episode Return")
    ax1.set_title("Level 6 (31x28) Learning Curves (51.2k steps)")
    ax1.grid(alpha=0.25); ax1.legend(loc="lower right")

    # Explained variance from markdown summary table
    ev_means, ev_mins, ev_maxs = [], [], []
    with open(os.path.join(TABLE_DIR, "task5_spatial_bridge_summary.md")) as f:
        lines = [l.strip() for l in f if l.strip().startswith("|")]
    for v, _, _ in variants:
        vals = []
        for ln in lines:
            parts = [p.strip() for p in ln.split("|")[1:-1]]
            if len(parts) == 5 and parts[0] == v:
                vals.append(float(parts[2]))
        ev_means.append(np.mean(vals)); ev_mins.append(np.mean(vals) - np.min(vals)); ev_maxs.append(np.max(vals) - np.mean(vals))

    x = np.arange(len(variants))
    ax2.bar(x, ev_means, color=[c for _, _, c in variants], yerr=[ev_mins, ev_maxs], capsize=4)
    ax2.set_xticks(x); ax2.set_xticklabels([l.replace(" ", "\n", 1) for _, l, _ in variants], fontsize=7.5)
    ax2.set_ylabel("Final Explained Variance"); ax2.set_ylim(0, 1.1)
    ax2.set_title("Critic Explained Variance (Mean & Range, 3 Seeds)")
    ax2.grid(axis="y", alpha=0.25)

    sm, slo, shi = [], [], []
    pm = []
    for v, _, _ in variants:
        sub = [r for r in eval_rows if r["variant"] == f"{v} (Shield)"]
        m, lo, hi = bootstrap_ci([float(r["score"]) for r in sub])
        e1, e2 = safe_err(m, lo, hi)
        sm.append(m); slo.append(e1); shi.append(e2)
        pm.append(np.mean([float(r["pellets"]) for r in sub]))
    bars = ax3.bar(x, sm, color=[c for _, _, c in variants], yerr=[slo, shi], capsize=4)
    for b, p in zip(bars, pm):
        ax3.text(b.get_x() + b.get_width() / 2, b.get_height() + 30, f"{p:.1f} dots", ha="center", va="bottom", fontsize=7.5)
    ax3.set_xticks(x); ax3.set_xticklabels([l.replace(" ", "\n", 1) for _, l, _ in variants], fontsize=7.5)
    ax3.set_ylabel("Shielded Eval Score (95% CI, n=450)"); ax3.set_ylim(0, 1850)
    ax3.set_title("Level 6 Shielded Eval Score & Pellets")
    ax3.grid(axis="y", alpha=0.25)
    save_fig(fig, "fig4_task5_spatial_bridge")


def plot_task6():
    curves = load_csv("task6_learning_curves.csv")
    eval_rows = load_csv("task6_baselines_episodes.csv")
    algos = [("ppo", "PPO (Raw)", "#c0392b"),
             ("maskable_ppo", "MaskablePPO (No Override)", "#2980b9"),
             ("dqn", "DQN (Raw)", "#8e44ad")]

    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.0))
    for idx, lv in enumerate([1, 2]):
        lv_curves = [r for r in curves if int(r["level"]) == lv]
        binned = bin_curves(lv_curves, "algo", [a for a, _, _ in algos], max_t=102400, n_bins=20, value_col="score")
        for a, lbl, col in algos:
            c, m, lo, hi = binned[a]
            axes[idx].plot(c, m, label=lbl, color=col, lw=2)
            axes[idx].fill_between(c, lo, hi, color=col, alpha=0.16)
        axes[idx].set_xlabel("Training Timesteps (k)"); axes[idx].set_ylabel("Training Score")
        axes[idx].set_title(f"Level {lv} Training Curves (102.4k steps, 3 seeds)")
        axes[idx].grid(alpha=0.25)
        if idx == 0:
            axes[idx].legend(loc="upper left", fontsize=7.5)

    x = np.arange(2)
    w = 0.25
    for i, (a, lbl, col) in enumerate(algos):
        sm, slo, shi = [], [], []
        wms = []
        for lv in [1, 2]:
            sub = [r for r in eval_rows if r["variant"] == a and int(r["level"]) == lv]
            m, lo, hi = bootstrap_ci([float(r["score"]) for r in sub])
            e1, e2 = safe_err(m, lo, hi)
            sm.append(m); slo.append(e1); shi.append(e2)
            wms.append(np.mean([float(r["wall_collisions"]) for r in sub]))
        offs = (i - 1) * w
        bars = axes[2].bar(x + offs, sm, w, label=lbl, color=col, yerr=[slo, shi], capsize=3)
        for b, wc in zip(bars, wms):
            axes[2].text(b.get_x() + b.get_width() / 2, b.get_height() + 25, f"{wc:.0f}w", ha="center", va="bottom", fontsize=7)
    axes[2].set_xticks(x); axes[2].set_xticklabels(["Level 1", "Level 2"])
    axes[2].set_ylabel("Deterministic Eval Score (95% CI, n=450)"); axes[2].set_ylim(0, 960)
    axes[2].set_title("Eval Score (Annotations: Wall Hits/Ep)")
    axes[2].grid(axis="y", alpha=0.25)
    save_fig(fig, "fig5_task6_baselines")


def plot_task7():
    seq_rows = load_csv("task7_seq_curriculum_episodes.csv")
    int_rows = load_csv("task7b_interleaved_episodes.csv")
    levels = [1, 2, 3, 4, 5]
    series = [
        ("Seq Curriculum (Raw)", seq_rows, "Seq Curriculum ppo_100 (Raw)", "#c0392b"),
        ("Interleaved (Raw)", int_rows, "Interleaved PPO (Raw)", "#e67e22"),
        ("Seq Curriculum (Shield)", seq_rows, "Seq Curriculum ppo_100 (Shield)", "#2980b9"),
        ("Interleaved (Shield)", int_rows, "Interleaved PPO (Shield)", "#27ae60"),
    ]
    x = np.arange(len(levels))
    w = 0.20

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    for i, (lbl, src, key, col) in enumerate(series):
        wm, wlo, whi = [], [], []
        sm, slo, shi = [], [], []
        for lv in levels:
            sub = [r for r in src if r.get("agent", r.get("variant")) == key and int(r["level"]) == lv]
            p, lo, hi = wilson_ci(sum(int(r["win"]) for r in sub), len(sub))
            e1, e2 = safe_err(p, lo, hi)
            wm.append(p); wlo.append(e1); whi.append(e2)
            m, a, b = bootstrap_ci([float(r["score"]) for r in sub])
            se1, se2 = safe_err(m, a, b)
            sm.append(m); slo.append(se1); shi.append(se2)
        offs = (i - 1.5) * w
        ax1.bar(x + offs, wm, w, label=lbl, color=col, yerr=[wlo, whi], capsize=2, error_kw={"lw": 0.8})
        ax2.bar(x + offs, sm, w, label=lbl, color=col, yerr=[slo, shi], capsize=2, error_kw={"lw": 0.8})

    ax1.set_xticks(x); ax1.set_xticklabels([f"Level {l}" for l in levels])
    ax1.set_ylabel("Win Rate (%)"); ax1.set_ylim(0, 108)
    ax1.set_title("Curriculum Forgetting: Win Rate (L1–L5, 95% Wilson CI)")
    ax1.grid(axis="y", alpha=0.25)

    ax2.set_xticks(x); ax2.set_xticklabels([f"Level {l}" for l in levels])
    ax2.set_ylabel("Mean Episode Score"); ax2.set_ylim(0, 1950)
    ax2.set_title("Curriculum Forgetting: Score (L1–L5, 95% Bootstrap CI)")
    ax2.grid(axis="y", alpha=0.25); ax2.legend(ncol=2, loc="upper right")
    save_fig(fig, "fig6_task7_forgetting")


def main():
    plot_task2()
    plot_task3()
    plot_task4()
    plot_task5()
    plot_task6()
    plot_task7()
    print("Saved PNG + PDF figures to", FIG_DIR)


if __name__ == "__main__":
    main()
