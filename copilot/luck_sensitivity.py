import numpy as np

from copilot import score


def valid_minute_luck(
    alarm: np.ndarray, valid: np.ndarray, windows: list[tuple[int, int]], reached: int, seed: int = 0
) -> float:
    """Return the share of slides reaching at least `reached` windows on the valid-minute circle.

    This check was added after the results were seen and does not replace the published check.

    Windows are half-open in original minutes. Both slide distance and the minimum
    separation are measured in watched minutes. Each slide preserves watched alarm time.
    """
    if alarm.shape != valid.shape or alarm.ndim != 1:
        raise ValueError("alarm and valid must cover the same minutes")
    minutes = np.flatnonzero(valid)
    if len(minutes) < 2 * score.WARN:
        raise ValueError("the sensitivity check needs at least two days of valid minutes")
    watched_windows = [tuple(minutes.searchsorted((first, stop))) for first, stop in windows]
    return score._luck(alarm[minutes], np.ones(len(minutes), dtype=bool), watched_windows, reached, seed)
