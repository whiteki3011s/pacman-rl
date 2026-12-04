"""Simple non-learning policies used as baselines.

RandomPolicy  - the 'before training' agent (uniform random over 4 actions).
BFSBot        - hand-written strategy: walk to the nearest pellet, avoid ghosts.
All policies expose act(game) -> action.
"""
import os
import random
from collections import deque

from .constants import DELTAS, WALL, PELLET, POWER


class RandomPolicy:
    name = "random"

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def act(self, game):
        return self.rng.randrange(4)


class BFSBot:
    name = "bfs_bot"

    def __init__(self, danger_radius=2):
        self.danger_radius = danger_radius

    def _danger_tiles(self, game):
        danger = set()
        for g in game.ghosts:
            if g.mode == "frightened":
                continue
            r, c = g.pos
            for dr in range(-self.danger_radius, self.danger_radius + 1):
                for dc in range(-self.danger_radius, self.danger_radius + 1):
                    if abs(dr) + abs(dc) <= self.danger_radius:
                        danger.add((r + dr, c + dc))
        return danger

    def act(self, game):
        danger = self._danger_tiles(game)
        start = game.pacman
        queue = deque([(start, None)])
        seen = {start}
        while queue:
            pos, first = queue.popleft()
            if pos != start and game.grid[pos] in (PELLET, POWER):
                return first
            for a in game.legal_moves(pos):
                dr, dc = DELTAS[a]
                n = (pos[0] + dr, pos[1] + dc)
                if n in seen or n in danger:
                    continue
                seen.add(n)
                queue.append((n, first if first is not None else a))
        # No safe path to a pellet: step to the legal move farthest from ghosts
        legal = game.legal_moves(start)
        if not legal:
            return 0

        def safety(a):
            dr, dc = DELTAS[a]
            n = (start[0] + dr, start[1] + dc)
            if not game.ghosts:
                return 0
            return min(abs(n[0] - g.pos[0]) + abs(n[1] - g.pos[1]) for g in game.ghosts)

        return max(legal, key=safety)


def _shielded_act(state, game, base_action_fn):
    """Apply configurable shield stages (masking, evasion override, anti-stall BFS)."""
    legal = game.legal_moves(game.pacman)
    if not legal:
        return 0

    active_ghosts = [g for g in game.ghosts if g.mode != "frightened"]
    ghost_pos = {g.pos for g in active_ghosts}

    if state.masked:
        safe_moves = [a for a in legal if (game.pacman[0] + DELTAS[a][0], game.pacman[1] + DELTAS[a][1]) not in ghost_pos]
        cand_moves = safe_moves if safe_moves else legal
    else:
        cand_moves = [0, 1, 2, 3]

    min_g_dist = min([abs(game.pacman[0] - g[0]) + abs(game.pacman[1] - g[1]) for g in ghost_pos] or [99])
    if state.evasion and min_g_dist <= 2:
        return max(cand_moves, key=lambda a: min([abs(game.pacman[0] + DELTAS[a][0] - g[0]) + abs(game.pacman[1] + DELTAS[a][1] - g[1]) for g in ghost_pos] or [99]))

    chosen = base_action_fn(game, cand_moves)

    if not state.anti_stall:
        return chosen

    if game.pellets_left < state.last_pellets or game.steps == 0:
        state.steps_since_pellet = 0
        state.last_pellets = game.pellets_left
    else:
        state.steps_since_pellet += 1

    state.recent_pos.append(game.pacman)
    is_looping = state.recent_pos.count(game.pacman) >= 3

    if min_g_dist <= 3:
        return chosen

    if (is_looping or state.steps_since_pellet > state.stall_patience) and game.pellets_left > 0:
        q = deque([(game.pacman, None)])
        seen = {game.pacman}
        while q:
            pos, first_act = q.popleft()
            if pos != game.pacman and game.grid[pos] in (PELLET, POWER):
                if first_act in cand_moves:
                    return first_act
            for a in game.legal_moves(pos):
                dr, dc = DELTAS[a]
                nxt = (pos[0] + dr, pos[1] + dc)
                if nxt not in seen and nxt not in ghost_pos:
                    seen.add(nxt)
                    q.append((nxt, first_act if first_act is not None else a))

    return chosen


class ShieldedPolicy:
    """Wraps any base policy (e.g. RandomPolicy, DQN) with the configurable shield."""

    def __init__(self, base_policy, masked=True, evasion=True, anti_stall=True, stall_patience=6, name=None):
        self.base_policy = base_policy
        self.name = name or f"shielded_{getattr(base_policy, 'name', 'policy')}"
        self.masked = masked
        self.evasion = evasion
        self.anti_stall = anti_stall
        self.stall_patience = stall_patience
        self.recent_pos = deque(maxlen=8)
        self.steps_since_pellet = 0
        self.last_pellets = 0

    def act(self, game):
        def pick(g, cand_moves):
            a = int(self.base_policy.act(g))
            if a in cand_moves:
                return a
            return cand_moves[0] if not isinstance(self.base_policy, RandomPolicy) else self.base_policy.rng.choice(cand_moves)

        return _shielded_act(self, game, pick)


class PPOPolicy:
    """Wraps a trained Stable-Baselines3 PPO model with action masking and anti-stall routing."""

    def __init__(self, path, deterministic=True, masked=True, anti_stall=True, stall_patience=6, evasion=True):
        import torch
        from stable_baselines3 import PPO
        from .observation import make_observation
        self._torch = torch
        self._obs = make_observation
        if isinstance(path, str):
            self.model = PPO.load(path, device="cpu")
            self.name = os.path.splitext(os.path.basename(path))[0]
        else:
            self.model = path
            self.name = "in_memory_ppo"
        self.deterministic = deterministic
        self.masked = masked
        self.evasion = evasion
        self.anti_stall = anti_stall
        self.stall_patience = stall_patience
        self.recent_pos = deque(maxlen=8)
        self.steps_since_pellet = 0
        self.last_pellets = 0

    def act(self, game):
        def pick(g, cand_moves):
            if not self.masked:
                return int(self.model.predict(self._obs(g), deterministic=self.deterministic)[0])
            obs = self._torch.as_tensor(self._obs(g)[None]).float()
            with self._torch.no_grad():
                dist = self.model.policy.get_distribution(obs)
                probs = dist.distribution.probs[0].cpu().numpy()
            return int(max(cand_moves, key=lambda a: probs[a]))

        return _shielded_act(self, game, pick)
