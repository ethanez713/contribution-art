# contribution-art

A ringed planet, a falling star and three ghosts, drawn on the 2025 contribution graph of
[@ethanez713](https://github.com/ethanez713?tab=overview&from=2025-12-01&to=2025-12-31).

![The picture in GitHub's dark and light themes](preview.png)

## How it works

GitHub shades each day in one of four greens, cut at quarters of the year's busiest day.
[`art.txt`](art.txt) holds one digit per day (0 to 4, one column per week, Sunday at the
top). [`paint.py`](paint.py) turns each digit into 0, 1, 3, 5 or 8 backdated commits, so
with a busiest day of 8 every square sits in the middle of its band. Contributions already
on a day are subtracted first.

## Draw your own

Edit the grid, then in a new empty repository:

```sh
python3 paint.py art.txt 2025 --user <your-login> --dry-run   # prints the commit count
python3 paint.py art.txt 2025 --user <your-login>
git push -u origin main
```

Pick a year you have little activity in: one busy day above 8 contributions rescales every
shade, and the script refuses rather than drawing a washed-out picture. The commits must
use an email on your GitHub account, and the repository must be public (or private
contributions shown on your profile).

## License

MIT, see [LICENSE](LICENSE).
