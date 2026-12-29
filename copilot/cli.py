"""The `copilot` command."""
import argparse
import hashlib
import json
from pathlib import Path

RESULTS = Path("results")  # in the folder the command is run from


def _test(args, parser) -> None:
    from copilot import data, report, rules  # slow to import, and `ask` does not need them

    study = rules.STUDIES[args.year]
    name = "results" if args.year == "2020" else f"results-{args.year}"

    try:
        path = data.download(study, args.data)
    except OSError as error:
        parser.exit(1, f"copilot: could not get the data: {error}\n")
    with path.open("rb") as file:
        sha256 = hashlib.file_digest(file, "sha256").hexdigest()
    report.write({"data_sha256": sha256, **report.run(data.minutes(path), study)}, RESULTS, study, name)
    print(f"Wrote {RESULTS / f'{name}.json'} and {RESULTS / f'{name.upper()}.md'}")


def _score(args, parser) -> None:
    from copilot import score_csv

    try:
        result = score_csv.evaluate(args.alarms, args.failures)
    except (OSError, ValueError) as error:
        parser.exit(1, f"copilot: {error}.\n")
    print(json.dumps(result, indent=2))


def _page(args, parser) -> None:
    from copilot import page

    try:
        page.write(args.data, RESULTS, args.out)
    except OSError as error:
        parser.exit(1, f"copilot: {error}\nRun `copilot test` for both years first.\n")
    print(f"Wrote {args.out}")


def _ask(args, parser) -> None:
    from copilot import search

    if not args.folder.is_dir():
        parser.error(f"no such folder: {args.folder}")
    pages = search.load(args.folder)
    if not pages:
        parser.error(f"no .txt documents with text in {args.folder}")
    quotes = search.answer(search.Index(pages), args.question)["answer"]
    if not quotes:
        print("Not found in these documents.")
    for item in quotes:
        print(f"\"{item['quote']}\"\n  {item['document']}, page {item['page']}\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="copilot", description="Early warnings for an air compressor.")
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    test = commands.add_parser("test", help="run every detector under the test rules and write results/")
    test.add_argument("--data", type=Path, default=Path("data"), metavar="FOLDER",
                      help="where the data is, or will be downloaded to (default: data)")
    test.add_argument("--year", choices=["2020", "2022"], default="2020",
                      help="which data: 2020 (PROTOCOL.md) or 2022 (PROTOCOL-2022.md)")
    test.set_defaults(run=_test, parser=test)

    score = commands.add_parser("score", help="score minute alarms against known failures")
    score.add_argument("alarms", type=Path, metavar="ALARMS.csv")
    score.add_argument("failures", type=Path, metavar="FAILURES.csv")
    score.set_defaults(run=_score, parser=score)

    page = commands.add_parser("page", help="draw both tests as one web page")
    page.add_argument("--data", type=Path, default=Path("data"), metavar="FOLDER", help="where the data is")
    page.add_argument("--out", type=Path, default=Path("site/index.html"), metavar="FILE")
    page.set_defaults(run=_page, parser=page)

    ask = commands.add_parser("ask", help="quote the pages that match a question")
    ask.add_argument("folder", type=Path, metavar="FOLDER", help="folder with .txt documents")
    ask.add_argument("question", help="the question, in quotation marks")
    ask.set_defaults(run=_ask, parser=ask)

    args = parser.parse_args(argv)
    args.run(args, args.parser)


if __name__ == "__main__":
    main()
