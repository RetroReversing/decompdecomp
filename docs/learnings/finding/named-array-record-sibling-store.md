---
title: A store m2c names by its own address is a member of the named record the call takes
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

What the function looked like: an 89-instruction state dispatcher of an N64 game, SN GCC 2.8.1
(`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`). A named global array (`char SYM[]`) holds a
record. One `switch` arm reads an element at `SYM + 0x6C + i * 4`, passes `SYM` to a call and then stores a value. The
target keeps `SYM`'s address in a saved register across the call and stores `sw $s1, 8($s0)`. m2c wrote that store as
its own address symbol (`D_xxxxxxxx = v`, the address being `SYM + 8`), which compiles to `lui; sw %lo(D_xxxxxxxx)`.

The source change (saved best 665, both edits needed):

- the element read `*(s32 *) ((u32) (base = SYM) + (u32) i * 4U + 0x6CU)` becomes `((R *) SYM)->results[i]`;
- the store after the call becomes `((R *) SYM)->mode = v`, `mode` at offset 8.

Together: 0. The element read alone scores 655, the store alone 810 to 815. A local `R *` in the arm is not needed, and
the plain `D_xxxxxxxx = 1;` / `= 0;` stores elsewhere may stay as they are or become members (both 0).

Failed experiments: `*(s32 *) (SYM + 8) = v` folds to the symbol plus 8 (815), and so does `((s32 *) SYM)[2] = v`
(600 with the element read as `((s32 *) SYM)[i + 0x1B]`). `prove_chain.py --families all` (400 of 578 children judged)
stayed at 665; `sibling_symbol_store_retarget` and `asm_member_view` give no children here.

What is controlled evidence and what is one function: the scores above are the app's judge on one function. A JSON rule
cannot carry the rewrite, because the member offset is only in the target's assembly; it is on the repair list.
