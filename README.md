# Skyler Battle Watcher

Tracks PK battles on [@skylerclarkk](https://www.tiktok.com/@skylerclarkk)'s TikTok LIVE
and records the results.

## Status

**Gate 1 — capture. PASSED** (2026-12-09). Four battles captured on a live run; scores,
placings, winner and handles all recoverable from the raw log.

**Gate 2 — parse. PASSED.** `parse_battles.py` turns the raw logs into one row per battle.

**Gate 3 — the tracker page.** `site/index.html` renders the record: W/L, best score, and
every battle with placing, scores and opponents. Live battles show as in-progress.

**Live page data.** While `log_battles.py` runs it keeps `site/battles.json` current:
rebuilt from the in-memory event stream (earlier logs are loaded once at startup, so the
full record stays), at most once every 5 seconds and only when the result changed,
written to a temp file and renamed so the page never reads a half-written file. A failed
rebuild is logged and the connection stays up. The raw JSONL is unchanged and stays the
source of truth; `parse_battles.py` produces the same file from it byte for byte. Turn
it off with `python log_battles.py --no-live-json`.

**Public page.** https://skyler-battle-watcher.vercel.app (and `/overlay.html`). The
logger pushes each new battles list to a one-row Supabase table (`skyler_battle_feed`,
public read-only); the hosted page reads that, localhost still reads `battles.json`.
Writes go through `skyler_put_battles`, which checks a key kept in the macOS Keychain
(service `skyler-battle-feed`). The public page only moves while the logger runs on this
Mac. Skip the push with `--no-public`.

Still single-creator. Multi-creator and always-on logging stay gated until this holds
across several nights.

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

## On stream

`site/overlay.html` is a stream overlay: live standings, score bars, the margin between
1st and 2nd, and tonight's W/L. Background is transparent, so in OBS add a **Browser
Source** pointing at `http://localhost:8000/overlay.html`, 900 x 420, and it composites
over the stream. It polls every 3 seconds.

It shows the battle in progress; between battles it holds the last result.

## The page

```bash
python3 log_battles.py                 # keeps site/battles.json current while live
python3 parse_battles.py logs --json   # or refresh it by hand from the logs
cd site && python3 -m http.server 8000 # open http://localhost:8000
```

`site/` is a single static page with no build step and no dependencies — it reads
`battles.json` sitting next to it (or, off localhost, the public feed — see `feed.js`)
and re-reads every 5 seconds, so leaving it open during a live session tracks the
running battle. Redeploy with `cd site && vercel deploy --prod`.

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
