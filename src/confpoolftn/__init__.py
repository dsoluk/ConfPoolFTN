"""Import football projections and rank games by projected margin."""

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{path}: missing or duplicate column names")
        rows = list(reader)
        if not rows or any(None in row or None in row.values() for row in rows):
            raise ValueError(f"{path}: empty CSV or malformed row")
        return rows


def rank_games(rows: list[dict[str, str]]) -> list[dict]:
    required = {"Week", "Home", "Away", "Home Pts", "Away Pts"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Projections must contain Week, Home, Away, Home Pts and Away Pts")
    games = []
    for row in rows:
        try:
            home_score, away_score = Decimal(row["Home Pts"]), Decimal(row["Away Pts"])
            if not home_score.is_finite() or not away_score.is_finite():
                raise ValueError("Scores must be finite")
        except (InvalidOperation, TypeError) as exc:
            raise ValueError("Invalid projected score") from exc
        home, away = row["Home"].strip(), row["Away"].strip()
        if not home or not away:
            raise ValueError("Home and away teams must be present")
        games.append({"week": row["Week"], "home": home, "away": away,
                      "home_score": home_score, "away_score": away_score,
                      "winner": home if home_score > away_score else away if away_score > home_score else "TIE",
                      "spread": abs(home_score - away_score), "total": home_score + away_score,
                      "home_dog": home_score < away_score})
    return sorted(games, key=lambda game: game["spread"], reverse=True)


def display_games(games: list[dict]) -> None:
    headers = ("Rank", "Week", "HOME", "Away", "Home pts", "Away pts", "Winner", "Spread", "Total", "Home dog")
    rows = [headers]
    for rank, game in zip(range(len(games), 0, -1), games):
        rows.append(tuple(map(str, (rank, game["week"], game["home"], game["away"],
                                    game["home_score"], game["away_score"], game["winner"],
                                    game["spread"], game["total"], "YES *" if game["home_dog"] else ""))))
    widths = [max(len(row[i]) for row in rows) for i in range(len(headers))]
    for index, row in enumerate(rows):
        print("  ".join(value.ljust(widths[i]) for i, value in enumerate(row)))
        if index == 0:
            print("  ".join("-" * width for width in widths))
    print("* HOME team is projected to lose (home underdog).")
    if games:
        scores = [(game[side], game[f"{side}_score"]) for game in games for side in ("home", "away")]
        for label, extreme in (("Highest", max), ("Lowest", min)):
            score = extreme(score for _, score in scores)
            teams = ", ".join(team for team, points in scores if points == score)
            print(f"{label} projected team score: {teams} ({score})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Import CSVs and rank projected football games.")
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads", help="Directory containing the two input CSVs")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Directory for saved imports (default: ./data)")
    args = parser.parse_args()
    paths = [args.downloads / "Dave.csv", args.downloads / "DVOA Game Projections.csv"]
    try:
        dave, projections = (read_csv(path) for path in paths)
        games = rank_games(projections)
        args.data_dir.mkdir(parents=True, exist_ok=True)
        output = args.data_dir / f"import-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex}.json"
        with output.open("x", encoding="utf-8") as destination:
            json.dump({"Dave.csv": dave, "DVOA Game Projections.csv": projections}, destination, indent=2)
            destination.write("\n")
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Import failed; input files were not moved: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    display_games(games)
    print(f"Saved both CSV datasets to {output}")
    failed = False
    for path in paths:
        try:
            subprocess.run(["gio", "trash", str(path)], check=True)
            print(f"Moved to Trash: {path}")
        except (OSError, subprocess.CalledProcessError) as exc:
            failed = True
            print(f"Could not move {path} to Trash: {exc}", file=sys.stderr)
    if failed:
        raise SystemExit(1)
