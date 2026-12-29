---
title: Reusing a dead pointer parameter inside a loop promotes it out of local-alloc
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

Symptom (`tarzan`, 49 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`):

- The target prologue emits `addiu $sp, $sp, -0x28; addu $v1, $a0, $zero` and reads the header through `$v1` even though `$a0` is never referenced after block 0.
- The saved best (score 115) matched all 49 instructions except that prologue copy (`move $v1, $a0` missing, 3 register rows `$a0` vs `$v1`).
- Inspecting `local-alloc.c` showed `qty_phys_copy_sugg[q72] = {4}` with `may_save_copy = 1`, and nothing in block 0 competes for `$a0`. Because `q72` lived only in block 0, `local-alloc` always kept it in `$a0`.

Source change and measured result (standalone `fast_judge.py` and app judge `compile_and_diff`):

- Baseline saved best (with two `do { } while (0)` scaffolds): **115**.
- Clean seed without `do { } while (0)` scaffolds: **165**.
- Reusing the dead pointer parameter `arg0` directly for the table entry pointer inside the loop (`arg0 = &table[pair[0]];`): **115 → 60** (emitted `move $a2, $a0` instead of `move $v1, $a0`, 12 register rows: `$a2` conflicted with the table base load in `$v1`).
- Keeping `p` as a separate pointer and reusing `arg0` for the relocated base (`s32 *p = &table[pair[0]]; arg0 = (u8 *)p + *p; temp_a0 = (u8 *)arg0 + ((pair[1] * 0x74) + 0x10);`): **115 → 0** (and **165 → 0** on the clean seed with both `do { } while (0)` scaffolds removed). Exact byte-identical match confirmed by the app judge.

Failed experiments (that stayed at 115 or got worse):

- `search_flags` across `-O2`, `-O3`, `-G8`, `-g3`, `-fno-strength-reduce`, `-fno-schedule-insns`, `-fno-caller-saves`, `-fno-rerun-cse-after-loop`, `-fno-cse-follow-jumps`, `-mabi=32`: all 115.
- `sn-n64-272-0001` (275), `sn-n64-272-0004` (1161), `sn-n64-272-0006` (1482), `sn-n64-281` (1183), `-O1` (585), `-fno-delayed-branch` (985).
- `const void *arg0`, `s32 arg0`, `register u8 *p = arg0`, typed `Hdr *arg0`, swapping the two prologue loads, commuting the pointer addition, inline helper reading the offset, `arg0 = p` before the loop: all 115.
- `volatile` parameter (510), returning `arg0` (376), reusing `arg0` as `temp_a0` (535) or as the second index `pair[1]` (175).
- Reusing `arg0` for `temp_v1` in a `for` loop (567 / 1702) or `do-while` without keeping `temp_v1` separate.

Why it works:

- Reassigning the dead parameter `arg0` inside the loop turns it from a block-0 local pseudo into a multi-block pseudo allocated by `global-alloc`, dropping `local-alloc`'s `may_save_copy` preference for `$a0`.
- Assigning `arg0 = (u8 *)p + *p;` after the `table[pair[0]]` load avoids conflicting with the table base in `$v1`, so `global-alloc` assigns `$v1` to `arg0` in both block 0 and the loop.

Automation:

- Added as schema 1 JSON rule `dead_param_reused_for_relocated_base` in `RetroReversing/decomp-repair#7957` (no Rust changes; emits 1 child scoring 0 on both the saved best and the clean seed, and 0 children on negative cases).

Evidence level:

- One function verified against the exact ROM judge; compiler mechanism verified against `gcc-2.7.2-kmc-source/local-alloc.c` and `passes.py` dumps.
