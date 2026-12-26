---
title: Two s16 locals set in both arms and kept four bytes apart in the frame are the x and z of a short vector (KMC GCC 2.7.2, 6182 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

mission-impossible func_80044D98, 212 instructions: turns a point by an object's angle, then moves a box's corners along x or z
by halfword sizes. The target writes a flag pair with `sh` to 0x10 and 0x14 of the frame in both arms of an `if` and loads both
again with `lh` in every later statement. As two `s16` locals GCC keeps them in saved registers.

Exact at the first compile once written from the target with the records of its matched caller (the app's judge: 0). The
smallest edits from the saved best, scored with the isolated judge:

- the pair as `struct { s16 x; s16 y; s16 z; } dir;` with `y` never set: 6182 -> 1705 alone; without it the rest stays at 5462.
  Six bytes is no register's size, so each use loads the member.
- no local for the object pointer (686 with it), nor for the box's width (885 with it): each statement reads the member.
- the two `y` updates together at the end, not in the order the target stores them (960 otherwise).
- `x0 = x1 = expr;` in place of one reused `t` (45 otherwise; one `t` per pair also works).

No effect either way: the three floats as `f32 [3]` or as a record; pi and 180 as literals or as the ROM's constants
(as a literal pi needs all its digits: 3.14159265358979 is 7 units off in the last byte).

The library's rules arm_set_halfword_pair_record_ends, twice_set_halfword_local_read_at_uses and
member_update_moved_beside_last_update (decomp-repair #6827), with field_pointer_local_read_again and local_web_split,
take the saved best to 0. One function's evidence.
