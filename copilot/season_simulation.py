"""Simulated fault-free oil temperatures. Run with python -m copilot.season_simulation.

Each assumed rise is an instant step at the start of week 2. There is no
gradual seasonal drift. Smoothing can suppress independent minute-by-minute
noise more than real oil temperature cycles, overstating sensitivity to small rises.
"""

import numpy as np
import pandas as pd

from copilot.score import WEEK, choose_level, episodes, smooth

ASSUMED_NOISE_SD_C = (1.0, 3.0)
RISES_C = (0, 0.5, 1, 2, 4)


def temperatures(seed: int, assumed_noise_sd_c: float) -> pd.Series:
    """Assume a constant 50 C baseline with independent Gaussian noise each minute."""
    index = pd.date_range("2020-01-01", periods=2 * WEEK, freq="min")
    noise = np.random.default_rng(seed).standard_normal(len(index))
    return pd.Series(50 + assumed_noise_sd_c * noise, index=index)


def simulate(seed: int, assumed_noise_sd_c: float) -> dict[float, pd.Series]:
    oil = temperatures(seed, assumed_noise_sd_c)
    valid = pd.Series(True, index=oil.index)
    cool = smooth(oil.iloc[:WEEK], valid.iloc[:WEEK])
    level = choose_level(cool, valid.iloc[:WEEK])

    alarms = {}
    for rise in RISES_C:
        shifted = oil.copy()
        shifted.iloc[WEEK:] += rise
        alarms[rise] = smooth(shifted, valid).iloc[WEEK:] > level
    return alarms


def main():
    print("Simulated oil starts at an assumed 50 C baseline. Each assumed rise happens "
          "instantly at the start of week 2, with no gradual seasonal drift.")
    print("Simulated noise is assumed independent each minute. Smoothing may suppress it "
          "more than real oil temperature cycles and overstate sensitivity to small rises.")
    print("Simulated alarms can merge into one long episode as temperatures rise. "
          "Read episode counts together with time in alarm.")
    for seed in range(3):
        for sd in ASSUMED_NOISE_SD_C:
            for rise, alarm in simulate(seed, sd).items():
                print(
                    f"Simulated fault-free week, seed={seed}, assumed noise SD={sd} C, "
                    f"assumed rise={rise} C, episodes={len(episodes(alarm))}, "
                    f"time in alarm={alarm.mean():.3%}"
                )


if __name__ == "__main__":
    main()
