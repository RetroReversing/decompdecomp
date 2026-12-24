---
title: A menu layout with loops that test at the top, member sums read first and a parameter stepped as the counter (-> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 99-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) that lays out
menu entries: one loop over a table of 0x40-byte entries taking the widest, a second that links each entry into a list
(two-word iterator copies, as in `iterator-slot-copies-scalar-typed-rewrite.md`) and places it. The frame is 0x68 with
s0-s7 and fp saved. Both loops in the target test at the top and end in `j`. The saved best (an m2c draft under another
compiler) stored through a null pointer: it was unfaithful and useless as a start.

The source change, and the measured result before and after (scores, the judge used):

The first typed rewrite scored 3785 (app's judge, isolated); 0 after:

- The loops written `while (1) { if (i < count) { ...; i++; } else { break; } }`, not `for` (GCC copies a `for`'s test
  to the bottom). From the otherwise exact source with `for` loops (1620) the library's `counted_for_head_test_endless`
  and `statement_slide` reach 0.
- The second loop indexes the table, `item = &D[i];`, and lets the loop optimizer make the pointer. A pointer stepped by
  hand in a `goto` loop reaches 35 with the registers of the hoisted values exchanged.
- The two placed coordinates are read before the first store of the three, `{ px = menu->x + x; py = menu->y + y;
  item->h = z - 0x14; item->x = px; item->y = py; }` (an inline setter gives the same). Three plain statements: 590.
  Library rule: `store_run_member_sums_read_first`.
- The `y` parameter is the running line position and its start is a copy: `start = y; menu->top = y; y += 5; ...
  y += 5; menu->height = y - start;`. A separate `line = y + 5` local: 980. Library rule:
  `param_reused_as_start_counter`.

Failed experiments that would otherwise be repeated:

`goto` loops with hand-stepped pointers (95 at best), `for (;;)` with `if (i >= count) break;` (1620), KMC GCC 2.7.2 at
-O1 and -O2 (5376 to 7720), and -O1 under SN (6112).

What is controlled evidence and what is one function: one function; each rule's child was measured on it.
