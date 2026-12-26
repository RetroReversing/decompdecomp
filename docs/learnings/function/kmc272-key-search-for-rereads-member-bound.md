---
title: A guarded key search is one for that reads its member bound again
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 32-instruction N64 function: a search of a counted table of (key, value) halfwords behind a header, a report call when
the key is missing. The target tests the count twice, `beqz $a3` before and after the table's address is made, and has a
frame 8 bytes larger than the calls need. m2c's draft, saved at 160: `if (n != 0) { t = base; if (n != 0) { key &= 0xFFFF;
p = t; loop_3: .. if (i < (s32) n) { goto loop_3; } } }` with a `char unused[8];` for the frame.

Source change (scores from the isolated judge, each from the same draft):

| edit | score |
| --- | --- |
| draft | 160 |
| the pad dropped | 164 |
| a `for` with the cursor kept, bound read from the header again | 899 |
| a `for` with the element from base and counter, same bound | 304 |
| that, and the report call without `key, i, n` | 4 |
| that, and the pad dropped | 0 |
| the last with the local count as the bound | 60 |

So the loop is `for (i = 0; i < h->count; i++) { if (t[i].key == (u16) key) break; }`: the count is read again in the
test though a local holds it. The frame's 8 bytes come with that read and need no pad. The app's judge recorded 0.

Failed: the bound as an `s32`, `u16` or `u32` local (64 with the pad), `i = 0` before the outer guard (265).

Controlled: decomp-repair `m2c_guarded_key_search_member_bound_for` takes the draft to 0 in one child. One function. That
the discarded reread is what leaves the stack word is a hypothesis: the dumps were not read.
