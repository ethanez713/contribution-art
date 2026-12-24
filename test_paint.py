import collections
import contextlib
import datetime as dt
import io
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import paint

ART_FILE = pathlib.Path(__file__).resolve().with_name("art.txt")
ART = ART_FILE.read_text().splitlines()


class GridTest(unittest.TestCase):
    def assert_rejected(self, lines, message):
        with self.assertRaisesRegex(SystemExit, message):
            paint.levels_by_day(lines, 2025)

    def test_art_covers_the_year_from_the_right_weekday(self):
        levels = paint.levels_by_day(ART, 2025)
        self.assertEqual(len(levels), 365)
        self.assertEqual(levels[dt.date(2025, 1, 1)], int(ART[3][0]))
        self.assertEqual(levels[dt.date(2025, 1, 5)], int(ART[0][1]))
        self.assertEqual(levels[dt.date(2025, 12, 31)], int(ART[3][52]))

    def test_rejects_a_missing_row(self):
        self.assert_rejected(ART[:6], "needs 7 rows")

    def test_rejects_rows_that_stop_before_december(self):
        self.assert_rejected([line[:20] for line in ART], "of the 365 days")

    def test_rejects_a_digit_outside_the_year(self):
        self.assert_rejected(["1" + ART[0][1:], *ART[1:]], "outside 2025")

    def test_rejects_anything_but_0_to_4(self):
        for bad in "5x² ":
            with self.subTest(bad):
                self.assert_rejected([*ART[:3], bad + ART[3][1:], *ART[4:]], "needs a digit 0-4")

    def test_rejects_a_grid_whose_darkest_shade_would_be_rescaled(self):
        self.assert_rejected([line.replace("4", "3") for line in ART], "at least one 4")


class ExistingContributionsTest(unittest.TestCase):
    def ask(self, returncode=0, stdout=""):
        reply = subprocess.CompletedProcess([], returncode, stdout)
        with mock.patch("subprocess.run", return_value=reply) as run:
            return paint.existing_contributions("007", 2025), run.call_args.args[0]

    def test_reads_the_days_that_have_contributions(self):
        week = {"contributionDays": [{"date": "2025-01-01", "contributionCount": 0},
                                     {"date": "2025-01-02", "contributionCount": 3}]}
        calendar = {"contributionCalendar": {"weeks": [week]}}
        found, _ = self.ask(stdout=json.dumps({"data": {"user": {"contributionsCollection": calendar}}}))
        self.assertEqual(found, {dt.date(2025, 1, 2): 3})

    def test_sends_the_login_as_a_literal_string(self):
        _, command = self.ask(stdout='{"data":{"user":{"contributionsCollection":{"contributionCalendar":{"weeks":[]}}}}}')
        self.assertEqual(command[command.index("u=007") - 1], "-f")

    def test_a_failed_lookup_stops_the_run(self):
        with self.assertRaisesRegex(SystemExit, "could not read the contributions of 007"):
            self.ask(returncode=1)


class PaintTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(scratch.name)
        inherited = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        isolated = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CEILING_DIRECTORIES": str(pathlib.Path(scratch.name).resolve().parent),
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        env = mock.patch.dict(os.environ, {**inherited, **isolated}, clear=True)
        env.start()
        self.addCleanup(env.stop)

        first_week = {dt.date(2025, 1, 1): "4", dt.date(2025, 1, 2): "2"}
        rows = [""] * 7
        for i in range(-3, 365):
            day = dt.date(2025, 1, 1) + dt.timedelta(days=i)
            rows[(i + 3) % 7] += first_week.get(day, "0") if day.year == 2025 else " "
        pathlib.Path("grid.txt").write_text("\n".join(rows))

    def paint(self, *options, existing=None):
        with mock.patch("sys.argv", ["paint.py", "grid.txt", "2025", *options]), \
                mock.patch("paint.existing_contributions", return_value=existing or {}), \
                contextlib.redirect_stdout(io.StringIO()):
            paint.main()

    def commits_per_day(self):
        log = subprocess.run(["git", "log", "--format=%ad %cd", "--date=iso"], check=True, capture_output=True, text=True)
        return collections.Counter(log.stdout.splitlines())

    def test_commits_reach_each_shade_net_of_existing_contributions(self):
        subprocess.run(["git", "init", "-q"], check=True)
        self.paint("--user", "someone", existing={dt.date(2025, 1, 2): 1})
        jan_1, jan_2 = "2025-01-01 12:00:00 +0000", "2025-01-02 12:00:00 +0000"
        self.assertEqual(self.commits_per_day(), {f"{jan_1} {jan_1}": 8, f"{jan_2} {jan_2}": 2})

    def test_dry_run_commits_nothing(self):
        subprocess.run(["git", "init", "-q"], check=True)
        self.paint("--dry-run")
        self.assertFalse(pathlib.Path(paint.CANVAS).exists())

    def test_refuses_contributions_it_cannot_subtract(self):
        for day, count in ((dt.date(2025, 1, 2), 4), (dt.date(2025, 1, 1), 9)):
            with self.subTest(count), self.assertRaisesRegex(SystemExit, "existing"):
                self.paint("--user", "someone", existing={day: count})

    def test_refuses_a_repository_with_commits(self):
        subprocess.run(["git", "init", "-q"], check=True)
        self.paint()
        painted = self.commits_per_day()
        with self.assertRaisesRegex(SystemExit, "already has commits"):
            self.paint()
        self.assertEqual(self.commits_per_day(), painted)

    def test_refuses_outside_a_repository(self):
        with self.assertRaisesRegex(SystemExit, "empty git repository"):
            self.paint()
        self.assertFalse(pathlib.Path(paint.CANVAS).exists())


if __name__ == "__main__":
    unittest.main()
