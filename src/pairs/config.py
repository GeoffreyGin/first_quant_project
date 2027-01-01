"""Load and sanity-check the strategy settings."""
import tomllib
from datetime import date
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "strategy.toml"


def load_config(path=DEFAULT_PATH):
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    validate(cfg)
    return cfg


def symbols(cfg):
    return sorted({s for p in cfg["pairs"] for s in (p["a"], p["b"])})


def validate(cfg):
    names = [frozenset((p["a"], p["b"])) for p in cfg["pairs"]]
    if any(len(n) != 2 for n in names) or len(set(names)) != len(names):
        raise ValueError("pairs must be unique and contain two different symbols")

    t = cfg["trading"]
    if not 0 <= t["exit_z"] < t["entry_z"] < t["stop_z"]:
        raise ValueError("need 0 <= exit_z < entry_z < stop_z")

    s, z = cfg["selection"], cfg["sizing"]
    if s["max_active_pairs"] * z["gross_per_pair"] > z["max_gross"] + 1e-9:
        raise ValueError("full set of pairs would exceed max_gross")

    order = [cfg["periods"][k] for k in ("development", "validation", "holdout")]
    edges = [date.fromisoformat(d) for period in order for d in period]
    if any(x >= y for x, y in zip(edges, edges[1:])):
        raise ValueError("periods must be in order and must not overlap")
