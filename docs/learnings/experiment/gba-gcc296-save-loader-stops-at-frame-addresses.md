---
title: "GCC 2.96 for GCC 3.0 code: a save loader falls from 10685 to 425 by four spellings, then stops at the priority of two frame addresses"
kind: experiment
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: observation
date: 2026-12-25
---

A 546-instruction Thumb function of a game built by GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md): it loads eight header
fields, checks four 16-bit checksums through two `u8[2]` buffers on the stack and fills a global record. Typed C is byte-exact
in the isolated judge under a scratch GCC 3.0 `-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`. Under 2.96 it does not match.

What worked, all scores from the isolated judge ("O1P" is `-O1 -freorder-blocks` with `-O2`'s passes named, which keeps
BRANCH_COST from moving the constant arms):

| Source and profile | score |
| --- | --- |
| the 3.0 source, `-O2 -freorder-blocks` | 10685 |
| the same source, O1P | 7475 |
| a pointer local read before a call whose result is stored: `s = D; s->x = f(arg + s->bank * n);` | 530 |
| a local of its own for each area that does this (`s`, `t`), not one shared | 425 |

- The pointer local matters because 2.96 makes the call before it computes the address the result goes to when the right side
  is the call itself; 3.0 loads the global pointer first (`ldr r3, [r3]` before the `bl`).
- These helped under both compilers: `if (...) s->flag = 1; else s->flag = 0;` and not a ternary, for a global pointer read again
  after the compare; `(u16) a != (u16) f()` with `s16` locals for `lsls`, `lsls`, `cmp`; a record that has a member of the
  pointer's own type, so that an `strh` through it may alias the global pointer and stays before the next `ldr`; a separate
  local for a negative result.

What is left at 425: the address of the global pointer and the two buffer addresses rotate through `r8`, `r9` and `r10`, and one
`ldr`/`str` pair is exchanged. 3.0 puts a REG_EQUAL note on every frame address, `update_equiv_regs` doubles its live length and
its priority halves; 2.96 does it only when cse has met the address in the same extended block
(gba-gcc296-frame-address-priority-of-gcc30.md). Without gain, compared as compiler output: about 17,000 mixes of flags over 11
spellings; the buffer addresses held in locals, passed to inline helpers or set in the call's arguments, in any of the four checks
(over 8,000 mixes); the global declared as an array, a record member, a literal, `const` or `volatile`; reserving or freeing any
one register (`-ffixed-r8` removes a few rows and breaks others). The variants with the fewest rows either read a buffer pointer
that not every path had set, or left the addresses to be made again (`add r2, sp, #4` for `mov r2, sl`).

The same limit in a second function (gba-gcc296-eight-byte-array-address-priority.md): `u32 *code = pair;` set at the top of
the function gives every pseudo its target register, but the address is then made there and not in the inner loop's guard, and the
name buffer's pointer goes straight to its stack slot: 2901, against 505 for the pointer set at the guard. About 9,000 mixes of
ordinary spellings (record or array, pointer position, inline readers, loop forms) did not get past that.

So when typed C is exact under 3.0 and only frame addresses hold the wrong registers under 2.96, stop spelling it: the function
needs GCC 3.0 itself. The source the `camelot-gcc` pack is built from has it, in its `gcc-3.0` folder.
