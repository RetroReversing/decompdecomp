---
title: An N64 resource table loader (a tag list scanned twice, a 16-tag switch) exact from typed C, an address read as a pointer and not as an integer (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 362-instruction loader (`func_80224010`, aero-fighters-assaul), filed under IDO 7.1 with a best of 6183 (6023 under 5.3). It opens a
table file, counts four kinds of entry in a first pass, sizes the pools, then stores each entry's address in the table its tag names.

Typed C read off the target scored 1285 at the first compile (1400 under 7.1): a record for the resource tables, a `u16` array for the
counts, `while ((tag = read(..)) != 0)`, one `for` a pass, `case 0: break;` and a `default`. Two edits made it exact:

| edit | 5.3 | 7.1 |
|---|---|---|
| first compile | 1285 | 1400 |
| `for (i = 0, p = data; ..)`, the pointer started after the counter in the header (target: `move $s3, $zero` before `lw $v1`) | 1025 | 1140 |
| the running address a `u8 *`, set by `addr = D;` twice, not an `s32` set by `(s32) D` | 0 | 125 |

- **An address cast to an integer is a value uopt keeps.** `addr = (s32) D;` written twice is one common subexpression: `lui $s0; addiu $s0`,
  `move $s1, $s0`, a frame word to keep it over the calls and a reload. Assigned to a pointer, each `addr = D;` builds the address again,
  as the target does (`lui $s1; addiu $s1` in both places). Declaring `D` as a scalar and casting `&D` changes nothing (1285).
- Either place of the second `addr = D;` is exact, before the `if` that leaves or just above the second loop. An `i = 0;`
  written above the `if` with it, and not in the second loop's header, is not (60).
- The best before kept the four counters in an array, `s32 sp50[4]`, copied out and in around each call. They are plain locals: their words
  are where the caller-saved registers go.

From m2c's untouched draft (22289 under 5.3): the compare tree written as the `switch`, arms in the target's block order, 7244. No repair
does that yet (request 1798176583-78f8), so a script did it. Then the library alone, with the rules of decomp-repair #5834:

| step | score |
|---|---|
| the draft with the `switch` | 7244 |
| spill webs named by the slot they are saved in (`m2c_saved_webs_named_by_home`, now asking for the save) | 826 |
| the counter's reset back in the `for` header (`m2c_hoisted_counter_reset_early_step_for`) | 273 |
| the unknown cursor `char *`, stepped by the size read in place (`m2c_unknown_cursor_entry_size_step`) | 58 |
| one local for both loops' counter, then for both pointers (`disjoint_local_merge`, `m2c_register_counter_suffix_merge`) | 38 |
| declarations in the order of the frame (`ido_sp_declaration_order`) | 0 |

- `ido_sp_declaration_order` offered at 58 is taken first (17) and nothing leads on from there: a word is left above the frame's first named
  slot. Merge the loops' locals first, then order them.
