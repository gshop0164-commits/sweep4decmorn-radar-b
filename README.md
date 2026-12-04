# Undervisited Radar: Rank the Next Roblox Breakout — Community-Signal Variant

[![Competition](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/gshop0164-commits/sweep4decmorn-radar-b/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/gshop0164-commits/sweep4decmorn-radar-b/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A program that reads one snapshot of Roblox game records and ranks the
under-25,000-visit games most likely to pass 100,000 visits within the
next 30 days. Entry for the
[Undervisited Radar](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty on make.fun.

## Approach: community signals, not visit momentum

Instead of chasing raw visit trends, this entry asks how much a game's
community loves it and whether that love is turning into a durable,
reachable audience:

- **Favorites rate** (`favorites / visits`) — players who favorite a game
  are the ones who come back and bring friends.
- **Average session length** — long sessions mean the game holds attention
  instead of burning through one curiosity visit.
- **Feasibility** — the recent daily audience as a share of the daily
  audience the game still needs to reach 100k visits in 30 days.
- **Recency shape** — recent days versus a week ago, the log-slope of the
  last week, and how often the daily count steps up: used to tell a steady
  community from a fading one-day spike.
- **Youth** — newer games have more runway left to grow.

Each signal becomes a within-snapshot percentile rank so no single raw
scale can dominate, then the ranks are combined with weights fitted on
the kit's 12 public practice snapshots. The daily series only shapes and
gates the list; it never ranks on its own.

**Week gating.** The median log-slope of *all* games in the snapshot
measures the platform's drift that week. Weeks where nothing broke out
drifted down (median log-slope below about −0.009) while even quiet
breakout weeks stayed above it, so below that line the program answers
with an empty list — any pick in a no-breakout week scores 0, an empty
list scores 1. The same drift sets how many picks to make: viral weeks
get 10, normal weeks 5, quiet weeks just the 2 most confident picks,
because with only 2–4 breakouts a long list dilutes the score.

## Local evaluation (kit checker, bar 0.4)

| case | score | case | score |
| ---- | ----- | ---- | ----- |
| ex1  | 1.00 pass | p07 | 0.45 pass |
| p01  | 0.00 fail | p08 | 0.68 pass |
| p02  | 0.00 fail | p09 | 0.33 fail |
| p03  | 0.77 pass | p10 | 1.00 pass |
| p04  | 0.49 pass | p11 | 1.00 pass |
| p05  | 0.49 pass | p12 | 1.00 pass |
| p06  | 0.57 pass | | |

**10/13 pass, sum of scores 7.76** — including all three no-breakout
weeks answered empty. The two quiet-week misses (p01, p02) are the
known noise floor of this approach: with only 2 breakouts, both must
land in the top 2 picks.

## Usage

The grader runs `python3 main.py` with no arguments, mounting one case
as `/input/<id>.in` and expecting `/output/<id>.out`. For a local run the
input and output paths may be given as arguments:

```sh
python3 main.py /path/to/snapshot.in /path/to/answer.out
```

Output is JSON: `{"ranked": ["g123", ...]}` (at most 10 ids, empty list
when the week looks like a no-breakout week). Deterministic — two runs
write the same bytes — and runs in ~0.05 s on a practice snapshot.
Python 3.13, standard library only.
