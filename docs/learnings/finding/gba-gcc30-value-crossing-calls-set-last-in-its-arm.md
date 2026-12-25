---
title: GCC 3.0 Thumb: of two constants an if/else sets, the one kept across calls is set last in each arm
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 136-instruction GBA panel drawer. Its loop draws four
boxes and picks two colours by `if (G->choice != i)`: one for the box, used at once, and one for the text, used after two
calls and so kept in `sb`. The target has one `mov sb, r3` after both arms (`movs r3, #15; movs r2, #10; L: mov sb, r3`, the
other arm behind the epilogue ending `movs r3, #6; movs r2, #15; b L`). Ours had a `mov sb, r3` in each arm, between the constants.

The rule: Thumb can't load a constant into a high register, so the value gets `movs r3, #K; mov sb, r3`. The two arms' ends are
merged only where they are the same, and only the `mov` is. Set last in the source, it is the last instruction of its arm.

The source change, and the measured result before and after (the isolated judge; the app recorded 0):

- `ink = 0xF; back = 0xA;` and `ink = 6; back = 0xF;` (the text's colour first in both arms): 270.
- `back = 0xA; ink = 0xF;` and `back = 0xF; ink = 6;`: 0. The library does it alone from the 270 (`repeated_block_order_swap`).

Two siblings from the same screen, 106 and 102 instructions, both 0 at the first compile as typed C and both recorded by the app:

- 106 instructions, from m2c's draft: 3065 -> 420 with the work-RAM routines as `long_call` symbols, 420 -> 0 with both of them `void`.
  Alone or together, a symbol for the state pointer, symbols for the tables, one string local or the string call written in each arm
  change nothing. The library gets there alone (`thumb_work_ram_thunk_call_long_call`, `discarded_result_void` twice).
- 102 instructions, from an agent's C with its callees corrected: 3020 -> 1085 with the screen pointer read from a member array
  (`base_offset_member_index`), -> 460 with the first string not in the loop's `text` local (`local_web_split`), -> 0 with the
  text drawer, whose result nobody reads, returning `s32` (`thumb_direct_callee_returns_word`). That rule could not fire in the app:
  the function had been split off another and its stored target was `.byte` rows, which `asm_matches` can't read. Given the listing it
  closes the chain. A split now writes such a tail as instructions; when no `asm_matches` rule fires, look at the stored assembly.

What failed: `prove_chain` with every family spent its 400 or 700 judged variants before the last step on both siblings; naming the
families finished the first in 42.

What is controlled evidence and what is one function: the arm order was varied alone on one function. The merge of the arms was read
off the two listings, not in the compiler's dumps.
