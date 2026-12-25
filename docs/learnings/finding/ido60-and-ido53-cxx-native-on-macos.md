---
title: IDO 6.0 and IDO 5.3's C++ front end run natively on macOS through a patched ido-static-recomp
kind: finding
compiler: ido-6.0, ido-6.0-tables4, ido-5.3-cxx
evidence: controlled
date: 2026-12-25
---

ido-static-recomp v1.2 knows neither compiler. `src/decompnet/patches/n64/ido-static-recomp-1.2.patch` adds them, and
`toolchains._build_ido_recomp` applies it, so `ido-6.0`, `ido-6.0-tables4` and `ido-5.3-cxx` need no Linux VM on a Mac.

IDO 6.0:

- Its programs come from the pinned IRIX pack. They expect libc's data at their own addresses (read from their GOTs:
  `IDO60` in `libc_impl.c`); with 5.3's or 7.1's addresses `cc` crashes.
- `ugen` needs `--conservative`, like 5.3's and 7.1's. `copt` can't be recompiled and is left out.

IDO 5.3 C++:

- The pack's `CC` is a script that runs `NCC` (a renamed `cc`) with the EDG front end `DCC/edgcpfe`, not `cfront`. All of
  these are in ido-static-recomp's own `ido/5.3`, with the pack's digests.
- `edgcpfe` calls its variadic `ucw_write` for a CVT record without the last argument in four places. On IRIX `$a3` still
  held a word-aligned buffer pointer; in recompiled C it held the caller's symbol number, and `uopt` aborts when bit 1 of
  that halfword is set (the original `uopt` too, given the same file). It showed as `uopt` dying with signal 6 on an array
  `new`. The patch passes 0. `uopt` wrote the same output for all 121 values tried with the bit clear.
- It makes an `ii_files` folder for a file with templates, so the runtime needs `mkdir`.
- `CC -use_cfront` is not available: a recompiled `cfront` built but crashed, and no project used the flag.

Controlled, against the original programs under the IRIX emulator, on homemade C and C++ (switches of 2 to 11 cases,
floats, 64-bit, struct copies, classes, multiple and virtual inheritance, member pointers, templates, static constructors,
`new[]`/`delete[]`, generated functions) at `-O1`, `-O2`, `-O3`, `-mips1`, `-mips2`, `-g3` and the packs' usual flags: 167
objects, 146 identical byte for byte. The other 21 have identical code and data and differ only in names or debug
information: `__sti__` names carry a host ID and the time, `__V` names a heap address, and `-g3` records the host, the
folder and the command line.

The 15 game functions one project had matched with these packs in the VM (13 `ido-6.0-tables4`, 2 `ido-5.3-cxx`) all score
0 with the native builds and the app's judge. A compile takes 0.03 to 0.16 s; the same objects took about 1.5 s emulated.

Not checked: an Intel Mac.
