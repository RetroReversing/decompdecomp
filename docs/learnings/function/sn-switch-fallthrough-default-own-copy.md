---
title: a case that falls into default gets its own copy, default last (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

A 157-instruction status-text handler with a jump table: each case formats a line with `sprintf`, sets a state and a
result, then a shared `if (i == p->selected) p->selected = -1;`. SN GCC 2.8.1, `sn-n64-281 -G0 -mips3 -O2 -mgas
-meb -mcpu=VR4300 -mhard-float -mfp64`. The target leaves one case by `j` with a `nop` into the default arm's load,
and the default arm is last.

The saved best (680) had that case fall through into `default:`, placed before the other cases. Exact (0) by:

- the case written on its own with the default's body, its call in `do { } while (0);`, and `break;`;
- `default:` moved to the end of the switch;
- the compared member read into a local before the two constant assignments, in both copies.

Measured by the exact judge, each part is needed: without the move 780, without the `do { } while (0);` 1430,
without the local in the default copy 620. A `goto` from the case into the default arm stops at 60 (two rows:
the argument load and the format string's `lui` swapped).

Failed: a clean typed rewrite scored 1295 to 2520 (the table base and the format's `lui` in the other order).

Repair: decomp-repair rule `switch_fallthrough_into_default_own_copy` gives the exact source from the saved best in
one child. One function; the rule keeps the program's meaning wherever it applies.
