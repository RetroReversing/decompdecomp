---
title: The reconstructed SN64 cpp stands in for every original cppn64.exe (2.8.1/0004, 0001, 0006) with the same objects
kind: finding
compiler: SN Systems N64 cppn64.exe (2.8.1/0004, 0001, 0006) and the reconstructed SN64 GCC 2.7.2-970404 cpp
evidence: controlled
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:

Not one function: all 445 C files of the pinned ultralib source (decompals/ultralib e24c836), preprocessed the way the
SN64 driver does (`consoles/n64/sn64.py`: `-P -undef -nostdinc -D_LANGUAGE_C -D__GNUC__=2`, the round intrinsics'
defines, ultralib's GCC defines and include folders). Three original preprocessors (the five packs share them):
2.8.1's `cppn64.exe` (sha256 277f1db5..., which sn-n64-272-0004 ships too), 0001's (fbf093ae..., also in
-0001-as0004) and 0006's (c319b3e5...), each through wibo-i686 under FEX-Emu on Linux Arm, against the reconstructed
SN64 GCC 2.7.2-970404 `cpp` built by the installer's recipe on Linux Arm (Debian bookworm arm64, clang 14), its LF line
ends made CRLF as the driver does.

The source change, and the measured result before and after (scores, the judge used):

Preprocessed text, 445 files each:
- 0006: 445 byte-identical.
- 2.8.1/0004: 374 byte-identical, 71 that differ only in blank lines (how many empty lines stand for a run of them).
- 0001: 96 byte-identical, 349 that differ only in blank lines. (0001's was the one already used on a Mac, compared
  before on a game's sources, where every file was byte-identical.)
Every non-blank line was the same in all 1,335 outputs.

Blank lines move the line numbers cc1n64 gives `-g` (`.loc`), but asn64 keeps none of them: one file's -g listings
from the two preprocessors differed in every `.loc`, and the PsyQ objects asn64 made from them were byte-identical.

The objects, through the real driver: every pack (sn-n64-281, -272-0001, -0001-as0004, -0004, -0006) at
-O0/-O1/-O2/-O3 with -g, the native cpp (the driver's `--native-cpp`, now taken on Linux Arm and for all three
hashes) against cppn64.exe under wibo (whose objects matched x86 in #10147): 8,885 of 8,885 objects byte-identical;
the other 15 of the 8,900 compiles failed on both sides alike.

The Mac's build of the same cpp (Apple clang, the toolchain folder a Mac app installs) printed the same bytes as the
Linux Arm build for all 445 files, so the wider hash set holds on a Mac too.

Speed on Linux Arm: cppn64.exe under FEX took about 0.25-0.28 s a file (it is JIT-compiled again every run), the native
cpp 0.04-0.06 s. A whole compile at -O2 -g, one at a time (with the launcher of
docs/learnings/finding/sn64-fex-server-held-the-compile-pipes.md): sn-n64-281 0.35 -> 0.26-0.27 s, sn-n64-272-0006
0.35 -> 0.24-0.26 s (22 files, two rounds). Over the whole corpus, two compiles at a time: 0.40 -> 0.28 s a file.

Failed experiments that would otherwise be repeated:

- Comparing preprocessed text byte for byte (the test 0001's preprocessor passed on a game) fails 2.8.1's and 0001's
  on ultralib by blank lines alone; compare the objects.

What is controlled evidence and what is one function:

Controlled: the same compilers, sources, flags and driver; only the preprocessor changed, and every object was compared.
C++ sources still use cppn64.exe (the driver passes no native cpp for them).
