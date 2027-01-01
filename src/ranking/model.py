"""Train once a year on the past, then score stocks for that year."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from .features import centred_rank


def make_model(kind, cfg):
    if kind == "linear":
        return Ridge(alpha=100.0)
    m = cfg["model"]
    return HistGradientBoostingRegressor(
        learning_rate=m["learning_rate"], max_iter=m["max_iter"], max_leaf_nodes=m["max_leaf_nodes"],
        min_samples_leaf=m["min_samples_leaf"], l2_regularization=m["l2_regularization"],
        early_stopping=False, random_state=0)


def stack(features, outcomes, decisions):
    """Inputs as decision x stock x feature, and the outcome ranks to learn."""
    cube = np.stack([features[n].loc[decisions].to_numpy() for n in features], axis=2)
    return cube, centred_rank(outcomes.where(~np.isnan(cube[:, :, 0]))).to_numpy()


def fit_rows(cube, target, rows, cfg, kind):
    x, y = cube[rows].reshape(-1, cube.shape[2]), target[rows].ravel()
    good = ~np.isnan(y) & ~np.isnan(x).any(axis=1)
    return make_model(kind, cfg).fit(x[good], y[good]), int(good.sum())


def fit(features, outcomes, decisions, rows, cfg, kind="trees"):
    """One model from the decisions numbered in rows, and how many examples it used."""
    return fit_rows(*stack(features, outcomes, decisions), rows, cfg, kind)


def walk_forward(features, outcomes, decisions, first_year, last_year, cfg, kind="trees"):
    """Scores for every decision in the years asked for.

    outcomes.loc[d] is known at the open after the decision following d. At the
    first decision of a year, number k, the newest usable example is number k - 2.
    """
    cube, target = stack(features, outcomes, decisions)
    started = decisions >= pd.Timestamp(cfg["model"]["first_training_date"])
    scores = pd.DataFrame(np.nan, decisions, outcomes.columns)
    models = {}
    for year in range(first_year, last_year + 1):
        this = np.flatnonzero(decisions.year == year)
        if not len(this):
            continue
        rows = np.flatnonzero(started[:max(this[0] - 1, 0)])
        model, _ = fit_rows(cube, target, rows, cfg, kind)
        models[year] = model
        for i in this:
            ready = ~np.isnan(cube[i]).any(axis=1)
            if ready.any():
                scores.iloc[i, np.flatnonzero(ready)] = model.predict(cube[i][ready])
    return scores, models
