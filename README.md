# Skyler Battle Watcher

Tracks PK battles on [@skylerclarkk](https://www.tiktok.com/@skylerclarkk)'s TikTok LIVE
and records the results.

## Status

**Gate 1 — capture. PASSED** (2026-12-09). Four battles captured on a live run; scores,
placings, winner and handles all recoverable from the raw log.

**Gate 2 — parse.** `parse_battles.py` turns the raw logs into one row per battle.

Not a site yet. Nothing is built on top of the parser until it has run across more than
one night of battles.

## Why not the official TikTok API

There is no official TikTok LIVE API. A TikTok for Developers account gets you Display
API (profile + uploaded videos), Content Posting, Data Portability and Research API —
none of which carry live or PK battle data. Battle scores travel over TikTok's internal
webcast stream, which is what `TikTokLive` decodes.

The developer account is still useful later, for pulling profile and video metadata to
dress the finished site.

## Setup

```bash
pip install -r requirements.txt
```

## Run

Start it while she is live:

```bash
python log_battles.py                 # defaults to skylerclarkk
python log_battles.py someoneelse     # any other handle
```

Output lands in `logs/<handle>_<utc timestamp>.jsonl`, one JSON object per line.
`logs/` is gitignored.

## What gets captured

| kind | event | what it carries |
|---|---|---|
| `battle` | `LinkMicBattleEvent` | match start, teams, participants |
| `armies` | `LinkMicArmiesEvent` | running score per side |
| `battle_end` | `LinkMicBattlePunishFinishEvent` | end of the match |
| `battle_task` | `LinkmicBattleTaskEvent` | in-battle task state |
| `gift` | `GiftEvent` | gifts and diamond values — the points |

Events are written raw rather than parsed. The exact field shape isn't knowable until a
real battle runs through it; the schema gets written from the log, not guessed ahead of it.

## Parsing

```bash
python parse_battles.py              # reads ./logs, writes battles.csv
python parse_battles.py logs --json  # also writes battles.json
```

Output, one row per battle: `battle_id, opened_utc, status, winner, owner_place,
owner_score, opponents, all_scores`.

## What the first real log showed

- Battles are **four-way**, not head-to-head. The result is a placing out of four, not a
  W/L. The tracker should show placing and score.
- `teamTotalScore` in the `armies` event is the running score; the last snapshot before
  `FINISH` is the final score.
- Anchor handles are not in a tidy field. They appear on user objects scattered through
  the stream, so `parse_battles.py` walks everything and builds an id -> handle map.
- Scores update continuously (~130 snapshots per battle), so a live score bar is
  available later at no extra cost.
- A battle still running has an `OPEN` with no `FINISH`; it is marked `in_progress` and
  its score is current, not final.

## Later

- Run across more nights, confirm the parser holds
- Store records, build the tracker front end
- Manual bracket mode for TABOOST events, where TikTok has no idea who is facing who
