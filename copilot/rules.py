"""The fixed numbers from PROTOCOL.md and PROTOCOL-2022.md. Everything else imports them from here."""
from dataclasses import dataclass

import pandas as pd

ANALOGUE = ["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"]
FAILURES = {
    "F1": (pd.Timestamp("2020-04-18 00:00"), pd.Timestamp("2020-04-18 23:59")),
    "F2": (pd.Timestamp("2020-05-29 23:30"), pd.Timestamp("2020-05-30 06:00")),
    "F3": (pd.Timestamp("2020-06-05 10:00"), pd.Timestamp("2020-06-07 14:30")),
    "F4": (pd.Timestamp("2020-07-15 14:30"), pd.Timestamp("2020-07-15 19:00")),
}
CHOOSE_FROM = pd.Timestamp("2020-03-01")
TEST_FROM = pd.Timestamp("2020-04-11")
WARN = pd.Timedelta(hours=24)
SMOOTH = 30  # minutes
JOIN = 60  # alarm minutes less than this far apart are one episode
FROZEN = 60  # minutes without any change
PER_WEEK = 1.0  # allowed alarm episodes per seven days watched, when choosing the level
SHIFTS = 1000


@dataclass(frozen=True)
class Study:
    """One data set with its failures and its three periods."""
    protocol: str
    url: str
    file: str
    failures: dict[str, tuple[pd.Timestamp, pd.Timestamp]]
    choose_from: pd.Timestamp
    test_from: pd.Timestamp
    about: str  # what a reader must know before the numbers
    lead_note: str = ""


STUDIES = {
    "2020": Study(
        protocol="PROTOCOL.md",
        url="https://archive.ics.uci.edu/static/public/791/metropt+3+dataset.zip",
        file="MetroPT3(AirCompressor).csv",
        failures=FAILURES, choose_from=CHOOSE_FROM, test_from=TEST_FROM,
        about="Four failures of one kind on one machine. This was not a blind test: the failure dates are public.",
        lead_note="F1 is reported as a whole calendar day, so its lead time and delay mean little.",
    ),
    "2022": Study(
        protocol="PROTOCOL-2022.md",
        url="https://zenodo.org/records/6854240/files/dataset_train.csv?download=1",
        file="dataset_train.csv",
        failures={
            "G1": (pd.Timestamp("2022-02-28 21:53"), pd.Timestamp("2022-03-01 02:00")),
            "G2": (pd.Timestamp("2022-03-23 14:54"), pd.Timestamp("2022-03-23 15:24")),
            "G3": (pd.Timestamp("2022-05-30 12:00"), pd.Timestamp("2022-06-02 06:18")),
        },
        choose_from=pd.Timestamp("2022-02-01"), test_from=pd.Timestamp("2022-02-21"),
        about="Three failures on one machine: two air leaks and one oil leak. This was not a blind test: the "
              "failure dates are public.",
    ),
}
