"""Install every free compiler and tool that has a Linux x86-64 build, for the offload worker's image.

`decomp setup` installs only what an N64 start needs; a worker searches functions from any ROM console, so it gets
all of them up front (a new Cloud Run instance must start ready). Proprietary packs are left out unless named below, and
the wine packs are skipped: the image has no wine. So are the emulator and porting tools, which a search never runs.

ACCEPT_PROPRIETARY (a build argument, comma-separated toolchain ids or `ido` for every IDO) installs those
proprietary packs too, for a worker image the user builds and keeps private for their own games: they accept the
licence by naming them, as they do in Setup. Such an image must not be pushed anywhere public.
"""
import json
import os
import sys
from pathlib import Path

SKIP = {"mupenre", "n64recomp", "torch"}
# Bump when this installer or toolchains.install changes how a pack is installed: the image's compiler layer is keyed
# on the manifest below, not on toolchains.py, so an unrelated edit there no longer reinstalls and re-uploads gigabytes.
INSTALLER_VERSION = 1
from decompnet import toolchains

accepted = {name.strip() for name in os.environ.get("ACCEPT_PROPRIETARY", "").split(",") if name.strip()}


def wanted_proprietary(tid: str) -> bool:
    return tid in accepted or ("ido" in accepted and tid.startswith("ido-"))


def chosen() -> list[tuple[str, bool]]:
    picked = []
    for tid, tc in sorted(toolchains.registry().items()):
        proprietary = tc.proprietary and wanted_proprietary(tid)
        if tid in SKIP or (tc.proprietary and not proprietary) or tc.local or tc.wine or not tc.supported:
            continue
        picked.append((tid, proprietary))
    return picked


if sys.argv[1:2] == ["--manifest"]:
    # What the layer installs, and nothing else: the chosen packs' own entries in toolchains.toml. The same list
    # gives the same file, so the install layer is reused however much else changed in toolchains.toml.
    data = toolchains._registry_data()
    entries = {tid: data[tid] for tid, _ in chosen()}
    Path(sys.argv[2]).write_text(json.dumps({"installer": INSTALLER_VERSION, "accepted": sorted(accepted),
                                             "packs": entries}, sort_keys=True, indent=1, default=str))
    sys.exit(0)

failed = []
for tid, proprietary in chosen():
    try:
        toolchains.install(tid, accept_license=proprietary, log=lambda line: print(f"  {line}", flush=True))
    except Exception as e:  # report and go on: one broken download shouldn't sink the image
        failed.append(tid)
        print(f"  ! {tid}: {e}", flush=True)
print(f"skipped after errors: {', '.join(failed) or 'none'}")
