"""Build the public tournament site data from finished Endstep events."""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "site.json"
STREAM_ROOT = Path(r"C:\Users\Tiago Penacho\Endstep Stream Integrator")
LOG_ROOT = Path(r"C:\Users\Tiago Penacho\Endstep Log Grabber\logs")
REPLAY_ROOT = Path(r"C:\Users\Tiago Penacho\EndStep Replay to Video")
VIDEO_SOURCES = [
    Path(r"C:\Users\Tiago Penacho\Endstep Video Encoder\videos\publish.json"),
    Path(r"C:\Users\Tiago Penacho\EndStep Replay to Video\videos\publish.json"),
]
DONE = {"complete", "completed", "finished"}
HOST_MARKERS = ("tiagopenacho",)
TIME_IN_TITLE = re.compile(r"(?:,?\s+)?(?:[01]?\d|2[0-3])(?::[0-5]\d|h)\b", re.I)

for path in (STREAM_ROOT, REPLAY_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from points_bot.endstep import Endstep  # noqa: E402
from points_bot.panel import read_env  # noqa: E402
from replay_video.pipeline import public_player_name  # noqa: E402


def public_name(name: object) -> str:
    if isinstance(name, dict):
        name = name.get("username") or name.get("name") or ""
    return public_player_name(str(name or "").strip())


def public_event_name(name: str) -> str:
    cleaned = TIME_IN_TITLE.sub("", str(name or ""))
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" ,")


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def host_client() -> Endstep:
    env = read_env(STREAM_ROOT / ".env")
    client = Endstep(env.get("ENDSTEP_USERNAME", ""), env.get("ENDSTEP_PASSWORD", ""))
    client.login()
    return client


def our_event(item: dict) -> bool:
    if item.get("isOrganizer"):
        return True
    organizer = str(item.get("organizerName") or item.get("organizer") or "").casefold()
    return any(marker in organizer for marker in HOST_MARKERS)


def known_ids(client: Endstep | None = None) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()

    def add(value: object) -> None:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            found.append(text)

    if client:
        for item in client.list_tournaments():
            if our_event(item):
                add(item.get("id"))
    if LOG_ROOT.is_dir():
        for folder in sorted(LOG_ROOT.iterdir()):
            if folder.is_dir():
                add(folder.name)
    if RAW.is_dir():
        for path in RAW.glob("*.json"):
            add(path.stem)
    for old in (
        "c7521fda-6393-4eef-b134-a87c05c4fee2",
        "1147de1a-4f64-4f91-8753-192ad999da36",
    ):
        add(old)
    return found


def load_videos() -> dict[str, str]:
    urls: dict[str, str] = {}
    for path in VIDEO_SOURCES:
        payload = load_json(path)
        for key, item in (payload.get("uploads") or {}).items():
            if not isinstance(item, dict) or not item.get("url"):
                continue
            match_id = str(item.get("matchId") or "")
            if not match_id:
                video = Path(str(item.get("video") or ""))
                sidecar = video.with_suffix(".youtube.json")
                if sidecar.exists():
                    match_id = str(load_json(sidecar).get("matchId") or "")
            if match_id:
                urls[match_id] = str(item["url"])
            elif key and "-" in str(key):
                urls.setdefault(str(key), str(item["url"]))
    return urls


def seat_name(seat: dict) -> str:
    return public_name(str(seat.get("username") or ""))


def match_from_pairing(pairing: dict, videos: dict[str, str]) -> dict | None:
    seats = [seat for seat in pairing.get("seats") or [] if isinstance(seat, dict) and seat.get("username")]
    status = str(pairing.get("status") or "")
    match_id = str(pairing.get("matchId") or "")
    if status == "bye" and seats:
        return {
            "a": seat_name(seats[0]),
            "b": "",
            "seedA": seats[0].get("seed"),
            "seedB": None,
            "gamesA": 2,
            "gamesB": 0,
            "result": "bye",
            "video": "",
        }
    if len(seats) < 2:
        return None
    left, right = seats[0], seats[1]
    games_a = int(left.get("gamesWon") or 0)
    games_b = int(right.get("gamesWon") or 0)
    winner = pairing.get("winnerSeat")
    if status == "double_no_show":
        result = "double_no_show"
    elif winner == 0 or (winner is None and games_a > games_b):
        result = "a"
    elif winner == 1 or (winner is None and games_b > games_a):
        result = "b"
    else:
        result = "draw"
    return {
        "a": seat_name(left),
        "b": seat_name(right),
        "seedA": left.get("seed"),
        "seedB": right.get("seed"),
        "gamesA": games_a,
        "gamesB": games_b,
        "result": result,
        "status": status,
        "video": videos.get(match_id, ""),
    }


def round_label(round_: dict) -> str:
    kind = str(round_.get("kind") or "")
    label = str(round_.get("bracketLabel") or "").strip()
    number = int(round_.get("roundNumber") or 0)
    if kind == "elimination" and label:
        return label
    return f"Round {number}" if number else "Round"


def event_from_payload(payload: dict, videos: dict[str, str]) -> dict | None:
    tournament = payload.get("tournament") if isinstance(payload.get("tournament"), dict) else payload
    if not our_event(tournament):
        return None
    status = str(tournament.get("status") or "").casefold()
    if status not in DONE:
        return None
    tournament_id = str(tournament.get("id") or "")
    rounds = []
    top_cut = []
    players: set[str] = set()
    for round_ in payload.get("rounds") or []:
        if not isinstance(round_, dict):
            continue
        matches = []
        for pairing in round_.get("pairings") or []:
            if not isinstance(pairing, dict):
                continue
            match = match_from_pairing(pairing, videos)
            if not match:
                continue
            matches.append(match)
            players.add(match["a"])
            if match["b"]:
                players.add(match["b"])
        row = {
            "number": int(round_.get("roundNumber") or len(rounds) + 1),
            "kind": str(round_.get("kind") or "swiss"),
            "label": round_label(round_),
            "matches": matches,
        }
        rounds.append(row)
        if row["kind"] == "elimination":
            top_cut.append(row)
    starts = str(tournament.get("startsAt") or "")
    return {
        "id": tournament_id,
        "name": public_event_name(str(tournament.get("name") or tournament_id)),
        "format": str(tournament.get("formatName") or tournament.get("formatId") or "Unknown"),
        "startsAt": starts,
        "date": starts[:10],
        "status": str(tournament.get("status") or ""),
        "url": f"https://endstep.cc/tournaments/{tournament_id}",
        "players": sorted(players, key=str.casefold),
        "playerCount": len(players),
        "rounds": rounds,
        "topCut": top_cut,
        "champion": public_name(tournament.get("winnerName") or payload.get("champion") or ""),
    }


def fetch_payloads(refresh: bool) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    if not refresh and any(RAW.glob("*.json")):
        return
    client = host_client()
    for tournament_id in known_ids(client):
        cache = RAW / f"{tournament_id}.json"
        if cache.exists() and not refresh:
            cached = load_json(cache)
            tournament = cached.get("tournament") if isinstance(cached.get("tournament"), dict) else cached
            if str(tournament.get("status") or "").casefold() in DONE:
                continue
        time.sleep(0.35)
        try:
            payload = client.tournament_payload(tournament_id)
        except Exception:
            continue
        tournament = payload.get("tournament") if isinstance(payload.get("tournament"), dict) else payload
        if not our_event(tournament):
            continue
        cache.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_site() -> dict:
    videos = load_videos()
    events = []
    if RAW.is_dir():
        for path in RAW.glob("*.json"):
            event = event_from_payload(load_json(path), videos)
            if event:
                events.append(event)
    events.sort(key=lambda row: str(row.get("startsAt") or ""), reverse=True)
    formats = sorted({str(event.get("format") or "") for event in events if event.get("format")}, key=str.casefold)
    return {
        "name": "Endstep Tournaments",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "formats": formats,
        "events": events,
    }


def refresh_site(refresh: bool = True) -> dict:
    fetch_payloads(refresh=refresh)
    payload = build_site()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def main() -> None:
    videos_only = "--videos-only" in sys.argv
    payload = refresh_site(refresh=not videos_only)
    print(f"wrote {OUT} events={len(payload['events'])} formats={len(payload['formats'])}")


if __name__ == "__main__":
    main()
