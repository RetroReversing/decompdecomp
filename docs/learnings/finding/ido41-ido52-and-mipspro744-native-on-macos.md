---
title: IDO 4.1, IDO 5.2 and MIPSpro 7.4.4 run natively on macOS, 4.1 through a translator of our own
kind: finding
compiler: ido-4.1, ido-5.2, mipspro-7.4.4
evidence: controlled
date: 2026-12-25
---

With these, no SGI pack needs the Linux VM on a Mac. The first two go through the patched ido-static-recomp v1.2 that
[IDO 6.0](ido60-and-ido53-cxx-native-on-macos.md) uses; IDO 4.1 can't.

IDO 5.2 (`IDO52` in the patch):

- libc's data addresses, read from the programs' GOTs, are its own. The `libc.so.1` in the pack is a later one: its
  symbol table gives other addresses.
- Its linker left `.dynamic`'s entry size 0, and `ujoin`'s `.rel.dyn` has the text section's number by chance.
- `ugen` gets `--conservative`, like 5.3's and 6.0's.

MIPSpro 7.4.4:

- libc's data is where 7.2's is (`IDO72`, which upstream has but never builds), so its region had to start on a 16 KB
  page for Apple Silicon.
- The driver carries SGI's license library: a function it was linked without (address 0), a hand-written `syssgi` system
  call (now returns -1, as on a machine that has no answer) and some more of libc. Without a license the original prints
  its notice and compiles; so does this.

IDO 4.1 (`src/decompnet/consoles/n64/ecoff_recomp`):

- Its programs are stripped, statically linked IRIX 4 ECOFF, so there is no import to replace by a library of ours. The
  whole program, IRIX's libc included, is translated instruction by instruction, with all registers in one structure and
  code entered by address, and about 30 system calls are written by hand. Stale registers and stack are the original's.
- `cpp` (`-cckr`) uses the shared `/lib/libc_s`, which is translated with it. It prints to a null `FILE` for each file,
  so address 0 has to be readable.
- `struct stat` is the 32-byte one: `ino` at 0, `dev` 4, `mode` 6, `nlink` 8, `uid` 10, `gid` 12, `rdev` 14, `size` 16,
  then the three times.
- clang's register allocator took a minute on `cc`'s 9,000-instruction `main`; pieces are cut at 1,500 instructions.

Controlled, against the original programs under the packs' IRIX emulators, on homemade C at `-O0` to `-O2`, `-mips1` to
`-mips3`, `-G 0` and `-G 8`, `-g`, `-g3`, `-cckr`, `-ansi`, `-KPIC`, `-float`, `-signed`, `-framepointer`, `-trapuv`
and the packs' usual flags. Every object both made has the same code and data:

| pack | identical | debug names only | both refuse |
| --- | --- | --- | --- |
| `ido-4.1` | 78 (but for ECOFF's time stamp) | 0 | 8 |
| `ido-5.2` | 72 | 12 | 18 |
| `mipspro-7.4.4` | 80 | 12 | 10 |

IDO 4.1's emulator differs from the compiler in three ways, so 30 more of its jobs have no pair of objects:

- it has no `wait`, so `cc` never learns that a pass failed: 20 sources with errors (both print the same ones) left an
  object there. Natively they are refused;
- `-g` and `-g3` fail there while looking up the current folder (10 jobs). Natively they work, with `/` as the folder in
  the debug information;
- `acpp` hung there on an `#include` with some options. Natively it doesn't.

A compile takes 0.03 to 0.1 s, against 1 to 3 s emulated.

Not checked: an Intel Mac; a game's own functions (no project had a match with these three).
