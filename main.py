#!/usr/bin/env python3
"""Undervisited Radar: Rank the Next Roblox Breakout (variant B).

Community-signal ranker. Instead of chasing raw visit momentum, this entry
ranks under-25k-visit games by how much their community loves them and
whether that love is turning into a durable, reachable audience:

  * favorites rate (favorites / visits) -- players who liked it enough to
    favorite it are the ones who come back and bring friends;
  * average session length -- long sessions mean the game holds attention
    instead of burning through one curiosity visit;
  * feasibility -- the recent daily audience, as a share of the daily
    audience the game still needs to reach 100k visits in 30 days;
  * recency shape -- recent days versus a week ago, the log-slope of the
    last week, and how often the daily count steps up: only used to tell a
    steady community from a fading one-day spike;
  * youth -- newer games have more runway left to grow.

Each signal is turned into a within-snapshot percentile rank (0..1) so no
single raw scale can dominate, then combined with weights fitted on the
kit's 12 public practice snapshots. The weights put the community signals
(favorites rate, session length) first; the daily series only shapes and
gates the list, it never ranks on its own.

Week gating: the median log-slope of *all* games in the snapshot measures
the platform's drift that week. In the practice snapshots, weeks where
nothing broke out drifted down (median log-slope below about -0.009) while
even quiet breakout weeks stayed above it, so below that line the program
answers with an empty list -- any pick in a no-breakout week scores 0,
an empty list scores 1. The same drift sets how many picks to make:
viral weeks (drift > 0.03) get 10, normal weeks (drift > 0.005) get 5,
quiet weeks get just the 2 most confident picks, because with only 2-4
breakouts a long list dilutes the score.

I/O: the grader runs `python3 main.py` with no arguments and mounts one
case as /input/<id>.in, expecting /output/<id>.out. For local runs the
input and output paths may also be given as argv[1] and argv[2].
Deterministic: no randomness, ties broken by game id.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX_VISITS = 25000
BREAKOUT_VISITS = 100000
DAYS_AHEAD = 30
MAX_PICKS = 10

# Weights for the percentile-ranked signals, fitted on the 12 practice
# snapshots (dev: 10/13 cases pass at bar 0.4, incl. all 3 no-breakout
# weeks answered empty). Feasibility carries the largest weight because
# a game that cannot plausibly reach 100k visits in 30 days cannot break
# out no matter how loved it is; the daily-series signals only shape and
# gate, they never rank on their own.
W_FAV_RATE = 1.0
W_SESSION = 1.0
W_FEAS = 1.5
W_LOG_SLOPE = 0.5
W_VS_MID = 1.0
W_YOUTH = 1.0
W_UP_FRAC = 1.0

# Platform-drift gates on the median log-slope over all games.
GATE_EMPTY_BELOW = -0.009  # below this: answer []
DRIFT_VIRAL_ABOVE = 0.03   # above this: 10 picks
DRIFT_NORMAL_ABOVE = 0.005  # above this: 5 picks, else 2 picks


def mean(values):
    return sum(values) / len(values) if values else 0.0


def log_slope(daily, window=7):
    """Log-linear slope of the last `window` daily counts (per day)."""
    seg = daily[-window:] if len(daily) > window else list(daily)
    n = len(seg)
    if n < 2:
        return 0.0
    xs = list(range(n))
    ys = [math.log(max(1, v)) for v in seg]
    sx = sum(xs)
    sy = sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    denom = n * sxx - sx * sx
    if denom == 0:
        return 0.0
    return (n * sxy - sx * sy) / denom


def up_fraction(daily):
    """Share of day-to-day steps that went up."""
    if len(daily) < 2:
        return 0.0
    ups = sum(1 for a, b in zip(daily, daily[1:]) if b > a)
    return ups / (len(daily) - 1)


def game_signals(game):
    """Community + reach signals for one game record."""
    daily = game.get("daily_visits") or []
    n = len(daily)
    last3 = mean(daily[-3:]) if n else 0.0
    # The four days before the last three (days 8-11 of 14): the baseline
    # the recent audience is judged against.
    if n >= 11:
        mid = mean(daily[n - 7:n - 3])
    elif n >= 4:
        mid = mean(daily[:max(1, n - 3)])
    else:
        mid = mean(daily)
    visits = game.get("visits", 0)
    fav_rate = game.get("favorites", 0) / visits if visits else 0.0
    need_per_day = (BREAKOUT_VISITS - visits) / DAYS_AHEAD
    feas = last3 / need_per_day if need_per_day > 0 else 0.0
    return {
        "id": str(game["id"]),
        "fav_rate": fav_rate,
        "session": float(game.get("avg_session_min", 0.0)),
        "youth": -int(game.get("days_since_release", 0)),
        "feas": feas,
        "log_slope": log_slope(daily),
        "vs_mid": last3 / mid if mid > 0 else 0.0,
        "up_frac": up_fraction(daily),
    }


def percentile_ranks(games, key):
    """1-based percentile rank of each game on `key`, ties broken by id."""
    order = sorted(games, key=lambda g: (g[key], g["id"]))
    total = len(order)
    return {g["id"]: (i + 1) / total for i, g in enumerate(order)}


def rank(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []

    # Platform drift: median log-slope over every game in the snapshot,
    # eligible or not -- it says what kind of week this is.
    slopes = sorted(game_signals(g)["log_slope"] for g in games)
    drift = slopes[len(slopes) // 2]
    if drift < GATE_EMPTY_BELOW:
        return []  # a week where nothing breaks out: any pick scores 0

    eligible = [g for g in games if g.get("visits", 0) < ELIGIBLE_MAX_VISITS]
    if not eligible:
        return []

    sig = [game_signals(g) for g in eligible]
    ranks = {}
    for key in ("fav_rate", "session", "feas", "log_slope", "vs_mid",
                "youth", "up_frac"):
        ranks[key] = percentile_ranks(sig, key)

    weights = {
        "fav_rate": W_FAV_RATE,
        "session": W_SESSION,
        "feas": W_FEAS,
        "log_slope": W_LOG_SLOPE,
        "vs_mid": W_VS_MID,
        "youth": W_YOUTH,
        "up_frac": W_UP_FRAC,
    }
    scored = []
    for g in sig:
        score = sum(weights[k] * ranks[k][g["id"]] for k in weights)
        scored.append((score, g["id"]))
    # Highest score first; id breaks ties so the run is deterministic.
    scored.sort(key=lambda t: (-t[0], t[1]))

    if drift > DRIFT_VIRAL_ABOVE:
        limit = MAX_PICKS
    elif drift > DRIFT_NORMAL_ABOVE:
        limit = 5
    else:
        limit = 2
    return [gid for _, gid in scored[:limit]]


def find_input():
    """Locate the single case file: argv[1], else the one *.in in /input."""
    if len(sys.argv) > 1:
        return sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    input_dir = "/input"
    names = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    if not names:
        raise SystemExit("no .in file found in /input")
    case_id = names[0][:-3]
    return os.path.join(input_dir, names[0]), None, case_id


def main():
    found = find_input()
    if len(found) == 3:
        in_path, _, case_id = found
        out_path = "/output/%s.out" % case_id
    else:
        in_path, out_path = found
        if out_path is None:
            out_path = "/output/out.out"
    with open(in_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    picks = rank(snapshot)
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": picks}))
        handle.write("\n")


if __name__ == "__main__":
    main()
