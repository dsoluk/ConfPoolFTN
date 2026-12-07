"""Generate a local browser dashboard from a saved import."""

import argparse
import json
import sys
from html import escape
from pathlib import Path
from urllib.error import URLError

from confpoolftn import rank_games
from confpoolftn.market import fetch_market_spreads


def render_dashboard(games: list[dict], market_spreads: dict | None = None, market_status: str = "Market spreads not fetched") -> str:
    market_spreads = market_spreads or {}
    rows = []
    for rank, game in zip(range(len(games), 0, -1), games):
        cells = (rank, game["week"], f'{game["away"]} at {game["home"]}',
                 game["winner"], game["spread"], game["total"],
                 market_spreads.get((str(game["week"]).strip(), game["home"], game["away"]), "Unavailable"),
                 "Home underdog" if game["home_dog"] else "—")
        css = ' class="home-dog"' if game["home_dog"] else ""
        rows.append(f'<tr{css}>' + ''.join(f'<td>{escape(str(value))}</td>' for value in cells) + '</tr>')
    scores = [(game[side], game[f"{side}_score"]) for game in games for side in ("home", "away")]
    summaries = []
    if scores:
        for label, extreme in (("Highest", max), ("Lowest", min)):
            score = extreme(points for _, points in scores)
            teams = ", ".join(team for team, points in scores if points == score)
            summaries.append(f'<p>{label} projected team score: {escape(teams)} ({escape(str(score))})</p>')
    return '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Football projections</title><style>
body { font-family: sans-serif; max-width: 1000px; margin: 2rem auto; padding: 0 1rem; color: #17212b; }
.table-wrap { overflow-x: auto; } table { border-collapse: collapse; width: 100%; }
th, td { padding: .7rem; border-bottom: 1px solid #ccd4dc; text-align: left; white-space: nowrap; }
th { background: #e8edf2; } tr.home-dog { background: #fff1c2; } tr.home-dog td:last-child { font-weight: bold; }
</style></head><body><h1>Football projections</h1>
<p>Matchups are shown as away at home. Highlighted rows indicate home underdogs.</p>
<p>''' + escape(market_status) + '''</p>
<div class="table-wrap"><table><thead><tr><th>Rank</th><th>Week</th><th>Matchup</th><th>Winner</th><th>Projected spread</th><th>Game total</th><th>Market spread</th><th>Home underdog</th></tr></thead><tbody>
''' + '\n'.join(rows) + '</tbody></table></div>' + ''.join(summaries) + '</body></html>\n'


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a dashboard from a saved import.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Directory for saved imports and dashboard")
    parser.add_argument("--import-file", type=Path, help="Use a specific saved import instead of the latest")
    parser.add_argument("--output", type=Path, help="Dashboard HTML path (default: DATA_DIR/dashboard.html)")
    args = parser.parse_args()
    try:
        if args.import_file:
            source = args.import_file
        else:
            imports = sorted(args.data_dir.glob("import-*.json"))
            if not imports:
                raise ValueError(f"No saved imports found in {args.data_dir}; run confpoolftn first")
            source = imports[-1]
        with source.open(encoding="utf-8") as saved:
            projections = json.load(saved)["DVOA Game Projections.csv"]
        games = rank_games(projections)
        try:
            spreads, fetched = fetch_market_spreads()
            status = f"ESPN sportsbook spreads fetched {fetched}; update time of individual lines is not provided. Pregame games only."
        except (OSError, URLError, ValueError, KeyError, TypeError, AttributeError) as exc:
            spreads = {}
            status = f"Market spreads unavailable: {exc}"
        html = render_dashboard(games, spreads, status)
        output = args.output or args.data_dir / "dashboard.html"
        output.write_text(html, encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Dashboard failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Dashboard created: {output.resolve().as_uri()}")


if __name__ == "__main__":
    main()