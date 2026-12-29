---
title: libmus and NNSched linked into an N64 game: find them by comparing opcode sequences with every other project
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A Saffire N64 game (Top Gear Rally 2) still had 7 open functions (53 to 182 instructions, saved bests 245 to 7737) from
published libraries whose other routines were matched long ago. All seven are byte-identical from the published source, with
no pad, no `volatile` and no profile change. The app's judge gave every score below.

**How they were found.** For each open function, take the set of 6-instruction opcode sequences (operands dropped, the
`funct` field kept) and compare it with the same set for every big-endian MIPS function in the other projects (about
515,000). Rank matched donors by shared share, and look at anything above about 0.3. Then open the donor's *library*,
not only the donor: the neighbours in the same file are usually open too.

**libmus** (Software Creations' music library, `player.c`):

| routine | instructions | saved best | now |
| --- | --- | --- | --- |
| `__MusIntStartEffect` | 53 | 525 | 0 |
| `__MusIntFindChannelAndStart` | 118 | 475 | 0 |
| `__MusIntSetVolumeAndPan` | 93 | 245 | 0 |
| `__MusIntStartSong` | 160 | 920 | 0 |

- This build never hands out handle 0: `handle = next++; if (handle == 0) handle = next++;`. Drafts copied from games
  without that step stay 380 to 920 away. In `__MusIntStartSong` the step has to be written in the function's own body: as an
  inline function's result the handle takes another register (380 left; 40 after writing it directly, which was two swapped fields).
- `__MusIntStartEffect` is inlined twice in `__MusIntFindChannelAndStart`: write it as `static inline`, don't copy the stores.
- `__MusIntSetVolumeAndPan` uses the one `volume` local for the pan as well. A separate `pan` local costs registers.
- `channel_t` is 0x13C bytes here. Read `ppitchbend`/`pvolume` and their bases off the song-start stores before trusting a donor's
  order: they were swapped relative to the first guess.

**NNSched** (Nintendo's sample scheduler `nnsched.c`, the build with performance counters):

| routine | instructions | saved best | now |
| --- | --- | --- | --- |
| `nnScEventHandler` | 176 | 2305 | 0 |
| `nnScExecuteAudio` | 142 | 3660 | 0 |
| `nnScExecuteGraphics` | 182 | 7737 | 0 |

- `OSThread` is 8-byte aligned (it holds 64-bit registers). Declared as an array of `u32`, `NNSched` is 4 bytes short from
  `schedulerThread` on and every later field is off by 4; `u64 p[0x36]` made all three exact at once.
- The same scheduler is open, with the same instructions apart from addresses, in other games: `nnScExecuteAudio` matches a function
  of Waialae Country Club word for word.

**What the comparison can't find.** A library that no other project has matched. For that, look at strings and constants, and
compile the published files whole (`libjpeg-6b-whole-library-by-word-compare`).
