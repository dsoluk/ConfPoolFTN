import contextlib
import io
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from confpoolftn import display_games, main, rank_games
from confpoolftn.dashboard import main as dashboard_main, render_dashboard
from confpoolftn.market import fetch_market_spreads


class AppTests(unittest.TestCase):
    def test_dashboard_ranking_highlight_and_escaping(self):
        games = rank_games([
            {"Week": "1", "Home": "<DEN>", "Away": "KC", "Home Pts": "20", "Away Pts": "30"},
            {"Week": "1", "Home": "SF", "Away": "SEA", "Home Pts": "25", "Away Pts": "25"},
        ])
        html = render_dashboard(games)
        self.assertIn('<tr class="home-dog"><td>2</td><td>1</td><td>KC at &lt;DEN&gt;</td><td>KC</td><td>10</td><td>50</td><td>Unavailable</td><td>Home underdog</td></tr>', html)
        self.assertIn('<td>1</td><td>1</td><td>SEA at SF</td><td>TIE</td>', html)
        self.assertIn('Highest projected team score: KC (30)', html)
        self.assertIn('Lowest projected team score: &lt;DEN&gt; (20)', html)
        self.assertNotIn('<DEN>', html)

    def test_dashboard_latest_import_and_missing_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(sys, "argv", ["dashboard", "--data-dir", str(root)]), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    dashboard_main()
            for name, team in (("import-20260101.json", "OLD"), ("import-20260102.json", "NEW")):
                (root / name).write_text(json.dumps({"DVOA Game Projections.csv": [
                    {"Week": "1", "Home": team, "Away": "KC", "Home Pts": "20", "Away Pts": "10"}
                ]}))
            with patch.object(sys, "argv", ["dashboard", "--data-dir", str(root)]), patch("confpoolftn.dashboard.fetch_market_spreads", side_effect=OSError("offline")), contextlib.redirect_stdout(io.StringIO()):
                dashboard_main()
            self.assertIn('KC at NEW', (root / "dashboard.html").read_text())
            self.assertIn('Market spreads unavailable: offline', (root / "dashboard.html").read_text())
            self.assertEqual(len(list(root.glob("import-*.json"))), 2)

    def test_market_spreads_and_dashboard_matching(self):
        competitors = [{"homeAway": "home", "team": {"abbreviation": "WSH"}},
                       {"homeAway": "away", "team": {"abbreviation": "JAC"}}]
        data = {"week": {"number": 13}, "events": [{"competitions": [
            {"status": {"type": {"state": "pre"}}, "competitors": competitors,
             "odds": [{"details": "JAX -3.5", "provider": {"name": "DraftKings"}}]},
            {"status": {"type": {"state": "post"}}, "competitors": competitors,
             "odds": [{"details": "WAS -9"}]},
        ]}]}
        with patch("confpoolftn.market.urlopen", return_value=io.BytesIO(json.dumps(data).encode())):
            spreads, fetched = fetch_market_spreads()
        self.assertEqual(spreads, {("13", "WAS", "JAX"): "JAX -3.5 (DraftKings)"})
        self.assertTrue(fetched)
        games = rank_games([{"Week": "13", "Home": "WAS", "Away": "JAX", "Home Pts": "21", "Away Pts": "20"},
                            {"Week": "12", "Home": "WAS", "Away": "JAX", "Home Pts": "21", "Away Pts": "20"}])
        html = render_dashboard(games, spreads, "Fetched <now>")
        self.assertEqual(html.count("JAX -3.5 (DraftKings)"), 1)
        self.assertIn("Unavailable", html)
        self.assertIn("Fetched &lt;now&gt;", html)

    def test_display_extreme_scores_including_ties(self):
        games = rank_games([
            {"Week": "1", "Home": "A", "Away": "B", "Home Pts": "30", "Away Pts": "10"},
            {"Week": "1", "Home": "C", "Away": "D", "Home Pts": "10", "Away Pts": "30"},
        ])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            display_games(games)
        self.assertIn("Highest projected team score: A, D (30)", output.getvalue())
        self.assertIn("Lowest projected team score: B, C (10)", output.getvalue())

    def test_display_empty_games(self):
        with contextlib.redirect_stdout(io.StringIO()):
            display_games([])

    def test_ranking_and_ties(self):
        games = rank_games([
            {"Week": "1", "Home": "DEN", "Away": "KC", "Home Pts": "20.1", "Away Pts": "25.3"},
            {"Week": "1", "Home": "SF", "Away": "SEA", "Home Pts": "30", "Away Pts": "20"},
            {"Week": "1", "Home": "NYG", "Away": "DAL", "Home Pts": "10", "Away Pts": "10"},
        ])
        self.assertEqual([game["winner"] for game in games], ["SF", "KC", "TIE"])
        self.assertEqual(games[1]["spread"], Decimal("5.2"))
        self.assertEqual(games[1]["total"], Decimal("45.4"))
        self.assertTrue(games[1]["home_dog"])
        self.assertFalse(games[2]["home_dog"])

    def test_invalid_score(self):
        with self.assertRaises(ValueError):
            rank_games([{"Week": "1", "Home": "A", "Away": "B", "Home Pts": "NaN", "Away Pts": "1"}])

    def test_save_before_trash_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Dave.csv").write_text("TEAM,Week\nDEN,1\n")
            projection = root / "DVOA Game Projections.csv"
            projection.write_text("Week,Home,Away,Home Pts,Away Pts\n1,DEN,KC,20,25\n")
            data = root / "saved"
            def trash(*args, **kwargs):
                saved = list(data.glob("*.json"))
                self.assertEqual(len(saved), 1)
                self.assertEqual(json.loads(saved[0].read_text())["Dave.csv"][0]["TEAM"], "DEN")
            with patch.object(sys, "argv", ["app", "--downloads", str(root), "--data-dir", str(data)]), \
                 patch("confpoolftn.subprocess.run", side_effect=trash) as run, contextlib.redirect_stdout(io.StringIO()):
                main()
                self.assertEqual(run.call_count, 2)
            projection.write_text("bad,header\na,b\n")
            with patch.object(sys, "argv", ["app", "--downloads", str(root), "--data-dir", str(data)]), \
                 patch("confpoolftn.subprocess.run") as run, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main()
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()