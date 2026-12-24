"""Causal minute scores, before alarm smoothing."""

from collections.abc import Callable

import numpy as np
from pandas import DataFrame, Series
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from .rules import ANALOGUE


def oil(frame: DataFrame, learn: Series) -> Series:
    return frame["Oil_temperature"].where(frame["valid"])


def duty(frame: DataFrame, learn: Series) -> Series:
    valid = frame["valid"]
    running = frame["Motor_current"].gt(1.0).astype(float).where(valid)
    return running.rolling(30, min_periods=1).mean().where(valid)


def _pca(train, values):
    if not train.any():
        return np.mean(values**2, axis=1)
    model = PCA(n_components=0.90, svd_solver="full").fit(train)
    rebuilt = model.inverse_transform(model.transform(values))
    return np.mean((values - rebuilt) ** 2, axis=1)


def _forest(train, values):
    model = IsolationForest(n_estimators=200, random_state=0).fit(train)
    return -model.score_samples(values)


def _learned(frame: DataFrame, learn: Series, score: Callable) -> Series:
    valid = frame["valid"]
    values = frame.loc[valid, ANALOGUE].to_numpy(dtype=float)
    rows = np.flatnonzero((valid & learn).loc[valid])
    # Until two observations are available there is no variation to model.
    result = np.zeros(len(values))
    # Refit as the sample doubles during learning, then freeze the complete fit.
    size = 2
    while size <= len(rows):
        start = rows[size - 1]
        next_size = min(2 * size, len(rows))
        stop = rows[next_size - 1] if size < len(rows) else len(values)
        train = values[rows[:size]]
        scaler = StandardScaler().fit(train)
        batch = scaler.transform(values[start:stop])
        result[start:stop] = score(scaler.transform(train), batch)
        if size == len(rows):
            break
        size = next_size
    return Series(result, index=frame.index[valid]).reindex(frame.index)


def pca(frame: DataFrame, learn: Series) -> Series:
    return _learned(frame, learn, _pca)


def forest(frame: DataFrame, learn: Series) -> Series:
    return _learned(frame, learn, _forest)


DETECTORS: dict[str, Callable[[DataFrame, Series], Series]] = {
    "oil": oil,
    "duty": duty,
    "pca": pca,
    "forest": forest,
}
