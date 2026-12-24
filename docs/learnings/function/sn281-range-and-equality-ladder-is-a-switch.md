---
title: SN GCC 2.8.1, a range-and-equality if ladder was a switch with a call in each arm
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 45-instruction N64 message handler: values A and A+1 call one function on a global record, value A+2 first makes a
virtual call through that record's vtable and then the same call; every path then forwards the four parameters to
another function. SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target keeps the
record's address in a saved register for the virtual call only.

Measured with the app's judge:

- m2c's ladder, `if (v >= A) { if (v < A + 2) f(&G); else if (v == A + 2) { vcall; f(&G); } }`: 550.
- A switch whose `case A + 2:` falls through into the other cases: 981.
- A switch with `case A + 2: vcall; f(&G); break; case A: case A + 1: f(&G); break;`: 0. The compiler cross-jumps the
  shared call itself. A block local `p = &G` in the equality arm, used for both calls, is also 0 but not needed.
- The function had a per-function KMC GCC 2.7.2 -O2 profile, under which the switch scored 1926; the project default
  above (also its matched look-alikes' profile) is the one that matches.

The decomp-repair rule `range_ladder_equality_tail_switch` writes the switch from the ladder. One function; the
scores are controlled, the generalisation is not.
