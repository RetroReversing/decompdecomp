---
title: A libultra initialise function taken from another game's revision lacks calls and register stores the target has
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-25
---

An N64 boot routine of 207 instructions (libultra's initialise: status register, exception vectors, clock, TV type,
debug monitor). Its best, 6285, was the matched C of the same routine in another game. Two other agents had tuned the
vector copies and the monitor block, which were already right. What differed was the libultra revision: list the
target's `jal`s beside the C's calls before touching anything else.

The app's judge, each edit alone and then in this order:

| edit | alone | together |
| --- | --- | --- |
| before the monitor test: `if (cause() & 0x1000) { while (1) { } }`, then 1, 0x3FFF and 0xF stored to 0xA4500008, 0xA4500010, 0xA4500014 | 4718 | 4718 |
| the clock read (`cycles &= ~0xF; if (cycles != 0) { G = cycles; }`) is two argument-less calls in the target | 5085 | 3518 |
| `*dst++ = *src++; dst = K;` with `dst` never set: `dst = K;` first | 6566 | 320 |
| a one-shot `do { } while (0)` left in the monitor block opened | 6290 | 0 |

The three registers are the audio interface's, written through `*(volatile u32 *) 0xA4500008`. The pointer to the
monitor's header (0xBFF00000) must stay `volatile` too: without it the otherwise exact source scores 1620.

decomp-repair #5607's rules make the first three edits (`sdk_cause_wait_audio_registers_inserted`,
`sdk_clock_read_to_target_calls`, `unset_cursor_set_before_first_store`), reading the callees, the mask and the values
from the target; the older `fence_open` makes the last.

One function is the evidence. Not tried: other revisions, such as a target with only one of the calls.
