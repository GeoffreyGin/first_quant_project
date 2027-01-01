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


def walk_forward(features, outcomes, decisions, first_year, last_year, cfg, kind="trees"):
    """Scores for every decision in the years asked for.

    outcomes.loc[d] is known at the open after the decision following d. At the
    first decision of a year, number k, the newest usable example is number k - 2.
    """
    names = list(features)
    cube = np.stack([features[n].loc[decisions].to_numpy() for n in names], axis=2)
    target = centred_rank(outcomes.where(~np.isnan(cube[:, :, 0]))).to_numpy()
    started = decisions >= pd.Timestamp(cfg["model"]["first_training_date"])
    scores = pd.DataFrame(np.nan, decisions, outcomes.columns)
    models = {}
    for year in range(first_year, last_year + 1):
        this = np.flatnonzero(decisions.year == year)
        if not len(this):
            continue
        rows = np.flatnonzero(started[:max(this[0] - 1, 0)])
        x, y = cube[rows].reshape(-1, len(names)), target[rows].ravel()
        good = ~np.isnan(y) & ~np.isnan(x).any(axis=1)
        model = make_model(kind, cfg).fit(x[good], y[good])
        models[year] = model
        for i in this:
            ready = ~np.isnan(cube[i]).any(axis=1)
            if ready.any():
                scores.iloc[i, np.flatnonzero(ready)] = model.predict(cube[i][ready])
    return scores, models
