"""Pac-Man + Reinforcement Learning (pacman-rl): headless engine, Gymnasium env & neuro-symbolic bots."""

__version__ = "0.1.0"

from .bots import BFSBot, PPOPolicy, RandomPolicy, ShieldedPolicy
from .constants import DOWN, LEFT, RIGHT, UP
from .engine import PacmanGame, load_maze
from .env import PacmanEnv
from .levels import calc_stars, get_level, load_levels
from .observation import N_CHANNELS, make_observation

__all__ = [
    "__version__",
    "UP",
    "DOWN",
    "LEFT",
    "RIGHT",
    "N_CHANNELS",
    "PacmanGame",
    "PacmanEnv",
    "BFSBot",
    "RandomPolicy",
    "ShieldedPolicy",
    "PPOPolicy",
    "load_maze",
    "load_levels",
    "get_level",
    "calc_stars",
    "make_observation",
]
