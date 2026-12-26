"""Rooms your own computers are sharing, for the Join dialog's "My computers" list (docs/FEATURES.md, "Share with
your own computers").

A computer that shares a room at its tailnet address answers /collab/mine (collab.host_app) for any computer signed in
to the same Tailscale account, with the room and its invite. This module asks each of this computer's online peers, so
the Join dialog can offer "Game, on studio" instead of an invite link to paste. The game still has to be this
computer's own copy of exactly the host's, checked when joining, so nothing about the game travels.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from ..network import NetworkError
from . import collab, forkroom, lend

ROOM_PORT = collab.ROOM_PORT
PROBE_SECONDS = 10.0  # a computer with hundreds of projects takes a few seconds to list them (the host caches them)
AWAY_SECONDS = 120.0  # a computer silent for this long is said to be: one missed answer is routine
REFUSED: tuple = ()  # it answered, but wouldn't list anything for this computer


def ask(address: str) -> list[dict] | tuple | None:
    """The rooms the computer at `address` shares with its own account's computers: [] when it shares none,
    REFUSED when it doesn't take this computer for one of its account's, None when it didn't answer (decompdecomp isn't open there, or is a version without this)."""
    try:
        reply = httpx.get(f"http://{address}:{ROOM_PORT}/collab/mine", timeout=PROBE_SECONDS)
        if reply.status_code == 403:
            return REFUSED  # another account, or its own `tailscale whois` failed for a moment
        rooms = reply.json().get("rooms") if reply.status_code == 200 else None
        if rooms is None:
            return None
    except (httpx.HTTPError, ValueError, AttributeError):
        return None
    return [r for r in rooms or [] if isinstance(r, dict) and r.get("room")
            and (r.get("shared") is False or (r.get("invite") and r.get("address")))]


def local_projects(net) -> tuple[dict[str, str], list[dict]]:
    """(sha1 -> slug of this computer's project of that game, [{"slug", "room", "host", "sha1"}] for the projects joined
    to a room), read without opening any project that isn't open already."""
    games: dict[str, str] = {}
    links = []
    for row in net.store.all("SELECT id, slug FROM projects"):
        cfg = net.peek_project(row["id"], "SELECT config FROM projects WHERE id=?", row["id"])
        cfg = json.loads(cfg["config"]) if cfg else {}
        sha1 = forkroom.project_identity(cfg)
        if sha1:
            games.setdefault(sha1, row["slug"])
        link = cfg.get("link") or {}
        if link.get("room"):
            links.append({"slug": row["slug"], "room": link["room"], "sha1": sha1,
                          "host": urlsplit(link.get("url") or "").hostname or ""})
    return games, links


def joined_here(links: list[dict], computer: str, item: dict, others: set[str]) -> str | None:
    """This computer's project already joined to `item`, a project of `computer`. Two of your computers can each have a
    room of the same name for the same game, so the link's address says whose it is; an address that is none of your
    computers' (a tunnel, the LAN) counts when the game is the same."""
    for link in links:
        if link["room"] != item["room"]:
            continue
        if link["host"] == computer or (link["host"] not in others and link["sha1"] and link["sha1"] == item.get("sha1")):
            return link["slug"]
    return None


def invite(computer: str, item: dict) -> str | None:
    """The link for a shared project, at the computer's tailnet name whatever address its room uses: the server that
    listed it serves its rooms there too, and sends the game to a tailnet address only."""
    return f"http://{computer}:{ROOM_PORT}/join/{item['invite']}#room={item['room']}" if item.get("invite") else None


def open_project(net, uploads: Path, computer: str, room: str, *, merge: bool = False, log=print,
                 status: dict | None = None, ask=ask) -> str:
    """Open `room`, a project of `computer` (another of your computers, by its tailnet name), as a project here and
    return its slug: shared by that computer if it wasn't yet, the game copied from it unless this computer has it.
    One already joined is only looked up. A ROM project of the same game here would be joined to it (one project per
    game), its work sent along: only with `merge`, when the user said so."""
    status = (collab.tailscale_status() if status is None else status) or {}
    peers = {c["address"]: c["name"] for c in lend.own_computers(status)}
    if computer not in peers:
        raise NetworkError("That computer isn't online on your tailnet right now.")
    collab._join_progress(log, f"Asking {peers[computer]} for the project")
    item = next((r for r in ask(computer) or [] if r["room"] == room), None)
    if item is None:
        raise NetworkError(f"{peers[computer]} isn't showing that project right now. Is decompdecomp open there?")
    games, links = local_projects(net)
    if (slug := joined_here(links, computer, item, {c["address"] for c in lend.own_computers(status, offline=True)})):
        return slug
    local = games.get(item.get("sha1") or "")
    if local and item.get("kind") != "fork" and not merge:
        raise NetworkError("This computer has its own project of this game. Open it from the list to join the two.")
    link = invite(computer, item)
    if not link:
        collab._join_progress(log, f"Waiting for {peers[computer]} to share the project")
        link = collab.request_share(f"http://{computer}:{ROOM_PORT}", room)
    me = suggested_name((status.get("Self") or {}).get("DNSName") or "") or "my-computer"
    game, copied = None, uploads / uuid.uuid4().hex[:8]
    try:
        if local:
            try:
                game = collab.project_game(net, local)
            except NetworkError:
                pass  # its game file is gone: the other computer's is as good
        if game is None:
            game = collab.fetch_game(link, copied, log=log)
        return collab.join_room(net, link, me, game, log=log)
    finally:
        shutil.rmtree(copied, ignore_errors=True)


def suggested_name(self_name: str) -> str:
    """This computer's tailnet name as a member name (letters, digits, - and _, at most 24)."""
    return re.sub(r"[^A-Za-z0-9_-]", "-", self_name.split(".")[0])[:24].strip("-")


def mine(net, status: dict | None = None, ask=ask, remembered: dict | None = None) -> dict:
    """{"tailscale": whether Tailscale answered, "name": a member name for this computer, "computers": [{"name",
    "rooms": [{"room", "title", "game_code", "kind", "functions", "matched", "shared", "link" (None until the host shares it: collab.request_share), "have", "joined", "project"}]}]} for
    each online computer of this Tailscale account that shares a room. `have` is this computer's own project of
    that game (its copy is used, so no file is asked for); `joined`: this computer is already in that room.

    `remembered` ({address: (name, rooms, when)}, kept by the caller between asks): what each computer last listed. One
    that is busy, asleep or not reached this time keeps its last list, with "away" once it has been silent for
    AWAY_SECONDS: each missed answer used to empty its projects out of the sidebar until the next one. A computer
    that answers with an empty list stopped sharing, and one that left the account is forgotten."""
    remembered = {} if remembered is None else remembered
    status = collab.tailscale_status() if status is None else status
    online = lend.own_computers(status) if status is not None else []
    if status is not None:
        account = {c["address"]: c for c in lend.own_computers(status, offline=True)}
        for address in [a for a in remembered if a not in account]:
            remembered.pop(address, None)
    else:  # Tailscale didn't answer here: what was seen is still the best answer
        account = {address: {"name": name, "address": address} for address, (name, _, _) in list(remembered.items())}
    asked = {computer["address"] for computer in online}
    found = online + [c for address, c in account.items() if address not in asked and address in remembered]
    games, links = local_projects(net) if found else ({}, [])
    addresses = set(account)  # offline ones too: whose room a project is in doesn't change when its computer sleeps
    with ThreadPoolExecutor(max_workers=max(1, min(8, len(online)))) as pool:
        answers = dict(zip([c["address"] for c in online], pool.map(lambda computer: ask(computer["address"]), online)))
    computers, quiet, now = [], [], time.time()
    for computer in found:
        address = computer["address"]
        rooms = answers.get(address)
        if rooms is None or rooms is REFUSED:
            _, kept, seen = remembered.get(address) or ("", None, now)
        else:
            kept, seen = rooms, now
            if rooms:
                remembered[address] = (computer["name"], rooms, now)
            else:
                remembered.pop(address, None)
        out = []
        for r in kept or []:
            here = joined_here(links, address, r, addresses)
            out.append({k: r.get(k) for k in ("room", "title", "game_code", "region", "kind", "functions", "matched",
                                              *collab.ROW_FACTS)}
                       | {"shared": bool(r.get("invite")), "computer_address": address,
                          "link": invite(address, r), "have": games.get(r.get("sha1") or ""),
                          "joined": here is not None, "project": here})
        if out:
            computers.append({"name": computer["name"], "rooms": out, "away": now - seen > AWAY_SECONDS})
        else:  # said in the sidebar, so a computer that doesn't show up is explained
            quiet.append({"name": computer["name"], "answered": rooms is not None})
    computers.sort(key=lambda c: c["name"])
    return {"tailscale": status is not None, "name": suggested_name((((status or {}).get("Self") or {}).get("DNSName") or "").rstrip(".")),
            "computers": computers, "quiet": sorted(quiet, key=lambda c: c["name"])}
