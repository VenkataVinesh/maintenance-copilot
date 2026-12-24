"""The fixed numbers from PROTOCOL.md. Everything else imports them from here."""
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
