"""
Gate 1: connect to a TikTok LIVE and dump every battle-related event to JSONL.

No database, no frontend. One job: prove the final score and winner are
recoverable from the stream.

    pip install TikTokLive
    python log_battles.py            # defaults to skylerclarkk
    python log_battles.py someoneelse
"""

import json
import sys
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

USERNAME = (sys.argv[1] if len(sys.argv) > 1 else "skylerclarkk").lstrip("@")
if not USERNAME:
    sys.exit("usage: python log_battles.py [tiktok_username]")

OUT = Path(__file__).parent / "logs"
OUT.mkdir(exist_ok=True)
LOGFILE = OUT / f"{USERNAME}_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.jsonl"

client = TikTokLiveClient(unique_id=f"@{USERNAME}")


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
    with LOGFILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
    print(f"[{row['ts']}] {kind}")


@client.on(ConnectEvent)
async def on_connect(event: ConnectEvent):
    print(f"connected to @{USERNAME} (room {client.room_id})")
    print(f"writing to {LOGFILE}")


@client.on(DisconnectEvent)
async def on_disconnect(event: DisconnectEvent):
    print("disconnected")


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
    client.run()
