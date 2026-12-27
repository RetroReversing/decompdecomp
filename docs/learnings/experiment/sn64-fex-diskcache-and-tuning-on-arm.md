---
title: FEX-Emu's disk cache and tuning options don't make SN64 compiles faster on Linux Arm
kind: experiment
compiler: SN Systems N64 GCC 2.8.1 through wibo-i686 under FEX-Emu FEX-2612.1
evidence: observation
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:

Not one function: 8 ultralib C files (decompals/ultralib e24c836) through the real driver (`consoles/n64/sn64.py`), the
sn-n64-281 pack's flags at `-O2 -g`, in Debian bookworm arm64 Docker on Apple Silicon (2 CPUs). Each option was set in
the environment of the `wibo` launcher (toolchains.FEX_LAUNCHER, the one that starts FEXServer itself), and its runs
were interleaved with runs of the plain launcher, three rounds.

The source change, and the measured result before and after (scores, the judge used):

Seconds a compile, mean of the rounds (plain launcher: 0.77, its rounds ranging 0.48-1.28 because the Docker VM shared
the Mac with other work):

| FEX setting | s a compile |
|---|---|
| none (the plain launcher) | 0.77 |
| `FEX_DISKCACHE=1 FEX_DISKCACHEANONCACHING=1 FEX_DISKCACHEPATH=...` | 0.75 |
| `FEX_MULTIBLOCK=0` | 0.76 |
| `FEX_MULTIBLOCK=1` | 0.80 |
| `FEX_SMCCHECKS=0` | 0.84 |
| `FEX_TSOENABLED=0` | 0.91 |

None is outside the noise, so none was shipped (and `SMCCHECKS=0`/`TSOENABLED=0` could change behaviour, so they would
have needed the corpus comparison besides).

FEX-2612.1's disk cache: with `FEX_DISKCACHE=1` FEX writes a Fossilize database of the blocks it ran
(`<DiskCachePath>/<hash>/RWCacheDB_*.foz`, 1.2 MB after one cc1n64 run, 44 MB after a few hundred compiles) but only
while a FEXServer is running; it logs no `Cache load` and the compiles were no faster. The PPA package ships no separate
cache generator (only FEX, FEXServer, FEXBash, FEXConfig, FEXGetConfig, FEXRootFSFetcher), and FEXServer's
"Generating cache for" path wasn't reached. wibo maps the PE into anonymous memory, so the anonymous-caching switch is
the one that could apply; it made no difference either.

Failed experiments that would otherwise be repeated:

- The disk cache and the five switches above, as measured. A prebuilt cache in the Arm image isn't worth building until a
  FEX release loads one for anonymous (wibo-mapped) code.
- What did make compiles faster was not a FEX option but the FEXServer's life:
  docs/learnings/finding/sn64-fex-server-held-the-compile-pipes.md.

What is controlled evidence and what is one function:

Observation: interleaved runs on a shared 2-CPU Docker VM, 8 files a run. A difference under about 20% can't be told
from the noise here; a native Arm cloud VM could measure finer.
