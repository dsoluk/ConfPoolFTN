### Football projections

Each week, from the project directory:

1. Put the new `Dave.csv` and `DVOA Game Projections.csv` in `~/Downloads`.
2. Run `uv run confpoolftn` to import them.
3. Run `uv run confpoolftn-dashboard`, then open the printed file URL in your browser (or open `data/dashboard.html`).

The import reads `Dave.csv`
and `DVOA Game Projections.csv` from `~/Downloads`, saves all rows from both
files in a timestamped JSON file under `data/`, and then moves the CSVs to
the desktop Trash using `gio`. Both inputs must be valid before either is
trashed. If Trash fails, the saved import remains available and the error
identifies any file that could not be moved.

Games are ranked by absolute projected score difference (largest first), with
ties in margin retaining their input order. The table shows both scores,
the projected winner (or `TIE`), game total, and marks home underdogs with
`YES *`. The `HOME` column identifies the home team in every game. The
browser dashboard shows the highest rank first, identifies the home team as
the second team in each matchup, highlights home underdogs, and shows the
highest and lowest projected team scores (including ties).

The dashboard uses the latest saved import by default. It does not import or
trash CSV files. Re-run it after each import to refresh the HTML. To view an
older import, use `uv run confpoolftn-dashboard --import-file PATH`. Use
`--data-dir PATH` to find imports in another directory, or `--output PATH` to
choose the HTML file location.

Each dashboard run fetches ESPN's current NFL scoreboard and displays the
available pregame sportsbook spread and provider for matching week and teams.
Run the dashboard command again and reload the page to refresh, including
shortly before Sunday kickoff. The displayed time is the fetch time, not the
line's update time; ESPN does not provide a freshness guarantee. Lines can
change or disappear after kickoff, and unavailable or unmatched games show
`Unavailable`. If the fetch fails, projections remain visible with an error.
The saved projections do not contain a season year, so use the current week's
import; older imports could match a current-season game with the same week and
teams. ESPN's unofficial endpoint may change or be unavailable.

Use `--downloads PATH` to select another input directory and `--data-dir PATH`
to select another destination for the saved imports. Run tests with
`python3 -m unittest discover -s tests`.