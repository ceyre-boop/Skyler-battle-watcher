# Skyler Battle Watcher

Records PK battle results from @skylerclarkk's TikTok LIVE and shows them on a static page.
Full background and gate status: [README.md](README.md).

## Key files

- [log_battles.py](log_battles.py): connects to the LIVE stream, writes raw events to `logs/*.jsonl`, keeps `site/battles.json` current.
- [parse_battles.py](parse_battles.py): turns logs into `battles.csv` / `battles.json` (one row per battle).
- [site/index.html](site/index.html): the tracker page. Kept deliberately simple (record, live battle, plain list); Colin rejected a busier redesign on 2026-12-09.
- [site/overlay.html](site/overlay.html): OBS stream overlay, polls `battles.json`.

## Run

```bash
pip install -r requirements.txt
python3 log_battles.py                       # while she is live
python3 parse_battles.py <logdir> --json     # rebuild site/battles.json by hand
cd site && python3 -m http.server 8001       # view the page
```

- `logs/`, `battles.json`, `site/battles.json` are gitignored. A fresh clone has no data; the logs may live in the sibling copy `~/Skyler-battle-watcher/logs`.
- Port 8000 is used by that sibling copy's server (OBS overlay points at it). Use another port for this copy.

## Test / deploy

- No test suite. Verify page changes by rendering it, e.g. headless Chrome `--screenshot` against the local server.
- No deploy config in the repo. `site/` is plain static files; pushing to `main` is the ship step.
