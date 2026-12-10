"""
Gate 1: connect to a TikTok LIVE and dump every battle-related event to JSONL.

No database, no frontend. One job: prove the final score and winner are
recoverable from the stream.

    pip install TikTokLive
    python log_battles.py            # defaults to skylerclarkk
    python log_battles.py someoneelse
    python log_battles.py --no-live-json   # raw log only, leave site/battles.json alone
    python log_battles.py --no-public      # keep the local page, skip the public one

While it runs it also keeps site/battles.json current (rebuilt at most every
5 seconds, only when something changed) so the tracker page updates live,
and pushes the same list to the public page's feed (public_feed.py).
"""

import argparse
import asyncio
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    ConnectEvent,
    DisconnectEvent,
    GiftEvent,
    LinkMicArmiesEvent,
    LinkMicBattleEvent,
    LinkMicBattlePunishFinishEvent,
    LinkmicBattleTaskEvent,
)

import parse_battles
import public_feed

ap = argparse.ArgumentParser()
ap.add_argument("username", nargs="?", default="skylerclarkk")
ap.add_argument("--no-live-json", action="store_true",
                help="don't keep site/battles.json updated while running")
ap.add_argument("--no-public", action="store_true",
                help="don't push the battles list to the public hosted page")
ARGS = ap.parse_args()

USERNAME = ARGS.username.lstrip("@")
if not USERNAME:
    sys.exit("usage: python log_battles.py [tiktok_username] [--no-live-json]")

ROOT = Path(__file__).parent
OUT = ROOT / "logs"
OUT.mkdir(exist_ok=True)
LOGFILE = OUT / f"{USERNAME}_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.jsonl"

client = TikTokLiveClient(unique_id=f"@{USERNAME}")

LIVE_JSON = None if ARGS.no_live_json else ROOT / "site" / "battles.json"
DEBOUNCE_S = 5.0
live = parse_battles.LiveBattles()
last_written = None  # bytes of the last site/battles.json we wrote
flusher = None
feed = None if (LIVE_JSON is None or ARGS.no_public) else public_feed.PublicFeed()


def seed_live():
    """Load the earlier logs once at startup, so the page keeps the full
    record (same as parse_battles.py) rather than just tonight."""
    global last_written
    for row in parse_battles.load(sorted(OUT.glob("*.jsonl"))):
        live.add(row)
    if LIVE_JSON.exists():
        last_written = LIVE_JSON.read_bytes()
    if feed is not None:
        feed.push(parse_battles.render_json(live.battles()))


def flush_live():
    """Rebuild and write site/battles.json if it changed. Never raises:
    a stale page is better than a dropped connection."""
    global last_written
    if LIVE_JSON is None or not live.dirty:
        return
    live.dirty = False
    try:
        data = parse_battles.render_json(live.battles())
        if data != last_written:
            parse_battles.write_atomic(LIVE_JSON, data)
            last_written = data
            print(f"updated {LIVE_JSON}")
            if feed is not None:
                feed.push(data)
    except Exception:
        live.dirty = True  # try again next tick
        print("live json rebuild failed (connection kept):", file=sys.stderr)
        traceback.print_exc()


async def flush_loop():
    while True:
        await asyncio.sleep(DEBOUNCE_S)
        flush_live()


def record(kind, event):
    """Append one raw event. Shape is unknown until a real battle runs, so
    keep everything and figure out the schema from the log afterwards."""
    try:
        payload = event.to_dict()
    except Exception:
        payload = {"repr": repr(event)}

    row = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "data": payload,
    }
    line = json.dumps(row, default=str)
    with LOGFILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(f"[{row['ts']}] {kind}")

    if LIVE_JSON is not None:
        try:
            # same dict parse_battles.py would read back from the file
            live.add(json.loads(line))
        except Exception:
            print("live json update failed (connection kept):", file=sys.stderr)
            traceback.print_exc()


@client.on(ConnectEvent)
async def on_connect(event: ConnectEvent):
    print(f"connected to @{USERNAME} (room {client.room_id})")
    print(f"writing to {LOGFILE}")
    global flusher
    if LIVE_JSON is not None and flusher is None:
        flusher = asyncio.create_task(flush_loop())
        print(f"keeping {LIVE_JSON} current (every {DEBOUNCE_S:.0f}s on change)")


@client.on(DisconnectEvent)
async def on_disconnect(event: DisconnectEvent):
    print("disconnected")
    flush_live()


@client.on(LinkMicBattleEvent)
async def on_battle(event):
    record("battle", event)


@client.on(LinkMicArmiesEvent)
async def on_armies(event):
    record("armies", event)


@client.on(LinkMicBattlePunishFinishEvent)
async def on_punish_finish(event):
    record("battle_end", event)


@client.on(LinkmicBattleTaskEvent)
async def on_battle_task(event):
    record("battle_task", event)


@client.on(GiftEvent)
async def on_gift(event):
    record("gift", event)


if __name__ == "__main__":
    if feed is not None and not feed.enabled:
        print("public feed off: no write key in Keychain (service skyler-battle-feed)",
              file=sys.stderr)
    if LIVE_JSON is not None:
        t0 = time.monotonic()
        try:
            seed_live()
            print(f"loaded earlier logs in {time.monotonic() - t0:.1f}s")
        except Exception:
            print("could not load earlier logs; page will show this session only",
                  file=sys.stderr)
            traceback.print_exc()
    try:
        client.run()
    finally:
        flush_live()
        if feed is not None:
            feed.wait()
