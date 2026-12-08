# Skyler Battle Watcher

Tracks PK battles on [@skylerclarkk](https://www.tiktok.com/@skylerclarkk)'s TikTok LIVE
and records the results.

## Status

**Gate 1 — capture.** Not a site yet. One script connects to the live and dumps every
battle event to a JSONL file. Nothing is built on top until a real battle proves the
final score and winner are recoverable from that log.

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

## Gate 1 passes when

A log from one real PK battle contains both sides' final scores and which side won.

If it does, the tracker site is plumbing on top of this.
If it doesn't, that was one evening, not a frontend.

## Later

- Parse the JSONL into a battle record (opponent, score, winner, duration)
- Store records, build the tracker front end
- Manual bracket mode for TABOOST events, where TikTok has no idea who is facing who
