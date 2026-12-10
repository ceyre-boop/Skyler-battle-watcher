"""
Gate 2: turn raw battle logs into one clean row per battle.

Reads the JSONL files written by log_battles.py and produces a table:
date, opponents, scores, placing, winner.

    python parse_battles.py                      # reads ./logs, writes battles.csv
    python parse_battles.py logs --out out.csv
    python parse_battles.py logs --json          # also dump battles.json
"""

import argparse
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

OWNER = "skylerclarkk"  # whose tracker this is


def load(paths):
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def collect_names(row, names):
    """Add any id -> handle pairs found in one row to `names` (first seen wins)."""

    def scan(node):
        if isinstance(node, dict):
            uid = str(
                node.get("id")
                or node.get("idStr")
                or node.get("userId")
                or node.get("userIdStr")
                or ""
            )
            handle = node.get("uniqueId") or node.get("displayId")
            if uid and handle:
                names.setdefault(uid, handle)
            for value in node.values():
                scan(value)
        elif isinstance(node, list):
            for value in node:
                scan(value)

    scan(row.get("data"))


def resolve_names(rows):
    """Anchor handles aren't in a tidy field — they appear on user objects
    scattered through the stream. Walk everything and collect id -> handle."""
    names = {}
    for row in rows:
        collect_names(row, names)
    return names


def is_battle_row(row):
    """True if build() would use this row (it carries a real battleId)."""
    bid = str((row.get("data") or {}).get("battleId") or "")
    return bool(bid) and bid != "0"


def render_json(battles):
    """The exact bytes written to battles.json."""
    return json.dumps(battles, indent=2).encode("utf-8")


def write_atomic(path, data):
    """Write bytes to a temp file next to `path`, then rename over it, so a
    reader never sees a half-written file."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


class LiveBattles:
    """Keeps what build() needs in memory as events arrive, so the battle
    list can be rebuilt without re-reading the log from disk."""

    def __init__(self):
        self.names = {}
        self.battle_rows = []
        self.dirty = False

    def add(self, row):
        before = len(self.names)
        collect_names(row, self.names)
        if is_battle_row(row):
            self.battle_rows.append(row)
            self.dirty = True
        elif len(self.names) != before:
            self.dirty = True

    def battles(self):
        return build(self.battle_rows, self.names)


def build(rows, names):
    """Group the stream into battles. Score comes from the last armies
    snapshot seen for that battleId — TikTok sends a running total, so the
    final snapshot is the final score."""
    battles = {}

    for row in rows:
        data = row.get("data") or {}
        bid = str(data.get("battleId") or "")
        if not bid or bid == "0":
            continue
        b = battles.setdefault(
            bid,
            {"battle_id": bid, "opened": None, "finished": None, "teams": {},
             "started": None},
        )
        if b["started"] is None:
            # joined mid-battle: no OPEN, but battleSettings has the start time
            ms = (data.get("battleSettings") or {}).get("startTimeMs")
            if ms and str(ms) != "0":
                b["started"] = datetime.fromtimestamp(
                    int(ms) / 1000, tz=timezone.utc).isoformat()

        if row["kind"] == "battle":
            action = data.get("action")
            if action == "OPEN" and b["opened"] is None:
                b["opened"] = row["ts"]
            elif action == "FINISH":
                b["finished"] = row["ts"]

        elif row["kind"] == "armies":
            for team in data.get("teamArmies") or []:
                tid = str(team.get("teamId") or "")
                if not tid or tid == "0":
                    continue
                b["teams"][tid] = int(team.get("teamTotalScore") or 0)
            if not data.get("teamArmies"):
                # 1-on-1 battles send no teamArmies: score is per-anchor hostscore
                for aid, side in (data.get("armies") or {}).items():
                    if not aid or str(aid) == "0" or not isinstance(side, dict):
                        continue
                    b["teams"][str(aid)] = int(side.get("hostscore") or 0)

    out = []
    for b in battles.values():
        if not b["teams"]:
            continue
        standing = sorted(b["teams"].items(), key=lambda kv: kv[1], reverse=True)
        players = [
            {
                "place": i + 1,
                "handle": names.get(tid, tid),
                "user_id": tid,
                "score": score,
            }
            for i, (tid, score) in enumerate(standing)
        ]

        top = standing[0][1]
        tied = [p for p in players if p["score"] == top]
        winner = "TIE" if len(tied) > 1 else players[0]["handle"]

        mine = next((p for p in players if p["handle"] == OWNER), None)

        out.append(
            {
                "battle_id": b["battle_id"],
                "opened_utc": b["opened"] or b["started"],
                "finished_utc": b["finished"],
                "status": "finished" if b["finished"] else "in_progress",
                "players": players,
                "winner": winner,
                "owner_place": mine["place"] if mine else None,
                "owner_score": mine["score"] if mine else None,
                "owner_won": bool(mine and mine["place"] == 1 and winner != "TIE"),
                "opponents": [p["handle"] for p in players if p["handle"] != OWNER],
            }
        )

    out.sort(key=lambda b: b["opened_utc"] or "")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logdir", nargs="?", default="logs")
    ap.add_argument("--out", default="battles.csv")
    ap.add_argument("--json", action="store_true",
                    help="also write battles.json (and site/battles.json for the page)")
    args = ap.parse_args()

    paths = sorted(Path(args.logdir).glob("*.jsonl"))
    if not paths:
        raise SystemExit(f"no .jsonl files in {args.logdir}/")

    rows = list(load(paths))
    names = resolve_names(rows)
    battles = build(rows, names)

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            ["battle_id", "opened_utc", "status", "winner",
             "owner_place", "owner_score", "opponents", "all_scores"]
        )
        for b in battles:
            w.writerow([
                b["battle_id"],
                b["opened_utc"],
                b["status"],
                b["winner"],
                b["owner_place"],
                b["owner_score"],
                ", ".join(b["opponents"]),
                "; ".join(f"{p['handle']}:{p['score']}" for p in b["players"]),
            ])

    wrote_json = []
    if args.json:
        targets = [Path("battles.json")]
        if Path("site").is_dir():
            # the tracker page reads this one
            targets.append(Path("site/battles.json"))
        for t in targets:
            write_atomic(t, render_json(battles))
            wrote_json.append(str(t))

    # summary
    done = [b for b in battles if b["status"] == "finished"]
    wins = sum(1 for b in done if b["owner_won"])
    print(f"{len(paths)} log file(s) -> {len(battles)} battle(s)")
    print(f"{OWNER}: {wins}W / {len(done) - wins}L across {len(done)} finished\n")
    for b in battles:
        flag = "" if b["status"] == "finished" else "  (in progress)"
        when = (b["opened_utc"] or "")[:16].replace("T", " ")
        print(f"  {when}  place {b['owner_place']}  "
              f"{b['owner_score']:>8}  vs {', '.join(b['opponents'])}{flag}")
    print("\nwrote " + ", ".join([args.out] + wrote_json))


if __name__ == "__main__":
    main()
