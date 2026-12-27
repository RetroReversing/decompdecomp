---
title: per-frame actor animation step, split default arm, repeated test through a copy, one local for constant picks
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-27
---

A 2763-instruction N64 function that picks a character's next animation from pad input, a flag word and three
animation tracks. The app's saved draft was m2c's at 143483; it is matched (0, the app's verdict). The profile did not
change.

**What carried most of it: typed records and inline helpers.** Rewriting the draft from the target with records for the
model, its three tracks and the actor, and `static inline` helpers for the repeated pieces (the flag test, a speed
level, an idle animation, a launch direction), gave 20180. Two neighbouring halfwords as one `{x, y}` record: 17855.

**Statement-level edits, each measured in turn:**

- `__builtin_abs(x)` in place of a hand-written absolute value, `flags | kind` in that order, and constant picks written
  `if (!test(M)) { v = B; } else { v = A; }` took 8396 to 5995.
- `static inline u8 level(void)` written with four `return`s, its result held in a `u8` (not `u32`).
- One `u16` local for every pick, the callee's inline return type `u16`: with an `s32` staging local before it the
  value landed in `$v1` instead of `$a1`.

**The last four steps, each undone alone in the finished source:**

- 1280 -> 0: a switch with arms 0, 1 and `case 2: default:` written `case 0`, `default`, `case 1`, `case 2`, where
  `case 2` repeats the default's body. jump.c turns `if (..) x = a; else x = b;` into `x = b; if (..) x = a;` when all
  jumps to the `x = b` arm come from the compares just before, and find_cross_jump joins a one-instruction arm with an
  equal arm of another switch only when a label stands before it or the arm its compare skips to follows it. The order
  of the arms decides both. The other 23 orders of these four arms kept 550 points or more over this one.
- 610 -> 0: `if (a == G || b == G || c == G) { if (a != G || ..) return; }` where the target jumps from the first compare
  past the second one, but not from the others, and loads `G` again. With plain `a != G` thread_jumps threads the first
  compare before cse, the label then has one use left, and cse carries `a != G` past it, so the other two are folded to
  `return`. A block-local copy, `u16 cur = a; if (cur != G ..`, is an extra instruction until cse has removed it, so the
  same threading happens only in the pass after cse2.
- 1820 -> 0: three calls with `C ? K1 : K2` as an argument, staged in the one `s32` local that also holds a later pick.
  sched.c gives the instruction that sets a register set only once top priority (birthing_insn_p), so a local of its own
  for the later pick moved it after the flag updates written behind it. Reusing an unrelated local for it reached 50.
- 45 -> 0: two `u16` locals declared before two others. Their priorities in global.c tie after rounding, so the
  declaration order decides which gets `$s6` and which `$s7`.

**Tried, not better:**

- For the switch, from 1540: a `goto` from one arm into the other switch's equal arm (2660), arms that each make the whole
  call (2130).
- For the repeated test, from 60: `(s16) G`, `a - G` and a comparison helper stayed at 60, the first compare not
  threaded; `do { } while (0)` around it gave 460 to 660.
- For the later pick: a fresh local, written as `?:` or as `if`/`else` (1820).

**Not established by the bytes:** the `cur` copy and the shared pick local are there for the code they give. They
are plausible source, but the original may have had another form with the same effect (an inline helper with a parameter
for the copy, for example).

The library had families for the second and fourth of the last four steps (`compound_compare_constant_local`,
`late_declaration_nest`). The first and third are JSON rules now: `default_label_group_split_before_last_arm` and
`constant_pick_arguments_share_pick_local` (decomp-repair #7576).
