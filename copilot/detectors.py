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
    model = PCA(n_components=0.90, svd_solver="full").fit(train)
    rebuilt = model.inverse_transform(model.transform(values))
    return np.mean((values - rebuilt) ** 2, axis=1)


def _forest(train, values):
    model = IsolationForest(n_estimators=200, random_state=0).fit(train)
    return -model.score_samples(values)


def _learned(frame: DataFrame, learn: Series, score: Callable) -> Series:
    """Fit once on the valid learning minutes, then score only the valid minutes after them."""
    known = frame.loc[learn & frame["valid"], ANALOGUE]
    if known.empty:
        raise ValueError("no valid minute to learn from")
    after = frame.loc[frame["valid"] & (frame.index > known.index[-1]), ANALOGUE]
    result = Series(np.nan, index=frame.index)
    if len(after):
        scaler = StandardScaler().fit(known.to_numpy())
        result[after.index] = score(scaler.transform(known.to_numpy()), scaler.transform(after.to_numpy()))
    return result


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
