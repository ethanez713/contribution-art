import datetime as dt
import pathlib
import unittest

import paint

ART = pathlib.Path(__file__).with_name("art.txt").read_text().splitlines()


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


if __name__ == "__main__":
    unittest.main()
