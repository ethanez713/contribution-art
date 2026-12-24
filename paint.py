"""Paint a 7-row grid of shade levels onto one year of a GitHub contribution graph.

Each digit 0-4 in the grid becomes that many commits' worth of shade on its day. GitHub
splits a year into four shades at quarters of its busiest day, so with a busiest day of
8 commits, 1/3/5/8 commits land in the middle of shades 1-4 and survive rounding.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys

COMMITS_PER_LEVEL = {0: 0, 1: 1, 2: 3, 3: 5, 4: 8}
CANVAS = "canvas.txt"


def levels_by_day(lines, year):
    if len(lines) != 7:
        sys.exit(f"the grid needs 7 rows, Sunday to Saturday, got {len(lines)}")
    start = dt.date(year, 1, 1)
    first_row = (start.weekday() + 1) % 7  # calendar rows run Sunday..Saturday
    levels = {}
    for row, line in enumerate(lines):
        for col, ch in enumerate(line):
            day = start + dt.timedelta(days=col * 7 + row - first_row)
            if day.year != year:
                if ch.strip():
                    sys.exit(f"row {row} col {col} is outside {year} but holds {ch!r}")
                continue
            if ch not in "01234":
                sys.exit(f"row {row} col {col} ({day}) needs a digit 0-4, got {ch!r}")
            levels[day] = int(ch)
    days_in_year = (dt.date(year + 1, 1, 1) - start).days
    if len(levels) != days_in_year:
        sys.exit(f"the grid covers {len(levels)} of the {days_in_year} days in {year}")
    if 4 not in levels.values():
        sys.exit("the grid needs at least one 4: GitHub scales every shade to the busiest day")
    return levels


def existing_contributions(user, year):
    query = ('query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){contributionsCollection(from:$f,to:$t)'
             '{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}')
    reply = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}", "-f", f"u={user}",
                            "-f", f"f={year}-01-01T00:00:00Z", "-f", f"t={year}-12-31T23:59:59Z"],
                           stdout=subprocess.PIPE, text=True)
    if reply.returncode:
        sys.exit(f"could not read the contributions of {user}")
    weeks = json.loads(reply.stdout)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {dt.date.fromisoformat(d["date"]): d["contributionCount"]
            for w in weeks for d in w["contributionDays"] if d["contributionCount"]}


def require_empty_repository():
    log = subprocess.run(["git", "rev-list", "-n1", "--all"], stdout=subprocess.PIPE)
    if log.returncode:
        sys.exit("run this inside a new, empty git repository")
    if log.stdout:
        sys.exit("this repository already has commits; paint into a new, empty one")


def commit(day, n, trailers):
    stamp = f"{day.isoformat()}T12:00:00+00:00"  # GitHub counts the day in the commit's own UTC offset
    env = {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
    with open(CANVAS, "a") as f:
        f.write(f"{day} {n}\n")
    subprocess.run(["git", "add", CANVAS], check=True)
    args = ["git", "commit", "-q", "-m", f"{day} ({n})"]
    for t in trailers:
        args += ["--trailer", t]
    subprocess.run(args, check=True, env={**os.environ, **env})


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("grid", type=pathlib.Path, help="7 lines, Sunday first, one column per week; ' ' for days outside the year")
    p.add_argument("year", type=int)
    p.add_argument("--user", help="GitHub login whose existing contributions to subtract (needs gh)")
    p.add_argument("--trailer", action="append", default=[], help="git trailer added to every commit")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()

    levels = levels_by_day(a.grid.read_text().splitlines(), a.year)
    have = existing_contributions(a.user, a.year) if a.user else {}
    if have and max(have.values()) > max(COMMITS_PER_LEVEL.values()):
        sys.exit(f"an existing day has {max(have.values())} contributions; it would rescale every shade")
    plan = {d: COMMITS_PER_LEVEL[lvl] - have.get(d, 0) for d, lvl in sorted(levels.items())}
    clash = [d for d, n in plan.items() if n < 0]
    if clash:
        sys.exit(f"existing contributions exceed the target shade on {clash}")
    print(f"{sum(plan.values())} commits over {sum(1 for n in plan.values() if n)} days")
    if a.dry_run:
        return
    require_empty_repository()
    for day, n in plan.items():
        for i in range(n):
            commit(day, i + 1, a.trailer)


if __name__ == "__main__":
    main()
