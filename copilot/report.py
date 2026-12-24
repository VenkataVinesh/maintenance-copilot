"""Run every detector on one study and write down what came out."""
import json
from pathlib import Path

import pandas as pd

from copilot import rules
from copilot.detectors import DETECTORS
from copilot.score import choose_level, evaluate, smooth

SIMPLE = ("oil", "duty")  # the protocol keeps a larger model only if it beats these
PERIODS = {"learn": "Learn normal behaviour", "choose": "Choose alarm levels", "test": "Test"}


def run(frame: pd.DataFrame, study: rules.Study = rules.STUDIES["2020"]) -> dict:
    """Results of every detector on the output of `data.minutes`."""
    index, valid = frame.index, frame["valid"]
    if index[0] >= study.choose_from or index[-1] < max(end for _, end in study.failures.values()):
        raise ValueError("the data must start in the learning period and reach the end of the last failure")
    period = {
        "learn": index < study.choose_from,
        "choose": (index >= study.choose_from) & (index < study.test_from),
        "test": index >= study.test_from,
    }
    learn = pd.Series(period["learn"], index=index)
    if not (valid & learn).any():
        raise ValueError("no valid minute to learn from")

    detectors = {}
    for name, detector in DETECTORS.items():
        score = smooth(detector(frame, learn), valid)
        level = choose_level(score[period["choose"]], valid[period["choose"]])
        alarm = score[period["test"]] > level
        detectors[name] = {"level": level, **evaluate(alarm, valid[period["test"]], study.failures)}
    return {
        "invalid_share": {name: float(1 - valid[rows].mean()) for name, rows in period.items()},
        "detectors": detectors,
    }


def _percent(share: float) -> str:
    return "under 0.01%" if 0 < share < 0.0001 else f"{share:.2%}"


def _slides(result: dict, key: str = "luck") -> str:
    return f"{round(result[key] * rules.SHIFTS):,} of {rules.SHIFTS:,}"


def _lead(minutes: int | None) -> str:
    return "none" if minutes is None else f"{minutes // 60} h {minutes % 60:02} min"


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(row) + " |" for row in [head, ["---"] * len(head), *rows]]


def _reading(name: str, result: dict) -> str:
    """What the numbers of one detector say, by fixed rules."""
    early, of = result["early"], result["of"]
    text = f"- `{name}` warned early for {early} of {of} failures. "
    if early == 0:
        text += "With no early warning the luck check says nothing: every slide is at least as good. "
    else:
        text += f"After sliding its alarms at random, {_slides(result)} slides did at least as well. "
    more = "more" if result["false_per_week"] > rules.PER_WEEK else "not more"
    return text + (
        f"Its false alarm rate in the test period is {more} than the {rules.PER_WEEK:g} alarm episode "
        "per week allowed when the level was chosen."
    )


def _comparisons(detectors: dict) -> list[str]:
    """Larger models against the simple ones, on the main score."""
    simple = [detectors[name]["early"] for name in SIMPLE if name in detectors]
    lines = []
    for name, result in detectors.items():
        if name in SIMPLE or not simple:
            continue
        early, of, best = result["early"], result["of"], max(simple)
        if early > best:
            end = f"more than the best simple detector ({best} of {of})."
        else:
            end = f"not more than the best simple detector ({best} of {of}). By the rules it is not kept."
        lines.append(f"- `{name}`, a larger model, warned early for {early} of {of}, {end}")
    return lines


def render(results: dict, study: rules.Study = rules.STUDIES["2020"]) -> str:
    """RESULTS.md. Every sentence is fixed or follows from the numbers."""
    detectors = results["detectors"]
    rows = []
    for name, result in detectors.items():
        early_low, early_high = result["early_interval"]
        false_low, false_high = result["false_interval"]
        rows.append([
            f"`{name}`",
            f"{result['early']} of {result['of']} ({early_low:.0%} to {early_high:.0%})",
            f"{result['noticed']} of {result['of']}",
            f"{result['false_per_week']:.2f} ({false_low:.2f} to {false_high:.2f})",
            _percent(result["alarm_share"]),
            _slides(result),
            _slides(result, "luck_noticed"),
        ])
    lines = [
        "# Results",
        "",
        f"Written by `copilot test` under the [test rules](../{study.protocol}). Do not edit by hand.",
        "",
        study.about,
        "",
        "## Detectors",
        "",
        *_table(
            ["Detector", "Warned early (95% interval)", "Noticed", "False alarms per week (95% interval)",
             "Time in alarm", "Luck, warned early", "Luck, noticed"],
            rows,
        ),
        "",
        ("A week is seven days of valid minutes. A long alarm that touches a failure window is not counted as "
         "false, so read false alarms together with time in alarm. The more random slides are at least as good, "
         "the less the result shows. Luck counts the random slides that did at least as well."),
        "",
        *[_reading(name, result) for name, result in detectors.items()],
        *_comparisons(detectors),
        "",
        "## Lead time",
        "",
        ("From the first alarm minute in the 24 hours before the failure to its reported start. "
         "\"none\" means no early warning."),
        "",
    ]
    failures = list(dict.fromkeys(f for result in detectors.values() for f in result["lead_minutes"]))
    lines += _table(
        ["Detector", *failures],
        [[f"`{name}`", *(_lead(result["lead_minutes"][f]) for f in failures)]
         for name, result in detectors.items()],
    )
    if study.lead_note:
        lines += ["", study.lead_note]
    longest = int(rules.WARN / pd.Timedelta(minutes=1))
    if any(longest in result["lead_minutes"].values() for result in detectors.values()):
        lines.append(
            f"{_lead(longest)} is the longest lead time counted: the alarm was already on when the window "
            "opened, and may have started before it."
        )
    lines += [
        "",
        "## Delay",
        "",
        "From the reported start to the first alarm minute after it. \"none\" means no alarm during the failure.",
        "",
        *_table(
            ["Detector", *failures],
            [[f"`{name}`", *(_lead(result["delay_minutes"][f]) for f in failures)]
             for name, result in detectors.items()],
        ),
    ]
    lines += [
        "",
        "## Invalid time",
        "",
        "Share of minutes with no reading or with frozen sensors.",
        "",
        *[f"- {PERIODS[name]}: {_percent(share)}" for name, share in results["invalid_share"].items()],
        "",
        "## Alarm levels",
        "",
        ("Chosen in the \"choose alarm levels\" period only. An alarm is a smoothed score above the level. "
         "Each detector has its own scale, so levels cannot be compared."),
        "",
        *[f"- `{name}`: {result['level']:.6g}" for name, result in detectors.items()],
        "",
        "## Data file",
        "",
        f"SHA-256: `{results['data_sha256']}`",
    ]
    return "\n".join(lines) + "\n"


def write(results: dict, folder: str | Path, study: rules.Study = rules.STUDIES["2020"], name: str = "results") -> None:
    folder = Path(folder)
    data, text = json.dumps(results, indent=2, allow_nan=False) + "\n", render(results, study)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.json").write_text(data, encoding="utf-8")
    (folder / f"{name.upper()}.md").write_text(text, encoding="utf-8")
