---
title: A never-true arm with several temporaries blocks low registers, and a dead noreturn call keeps a beq on a lone b (Thumb)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Three Thumb functions with offset-handle resolves, `old_agbcc -mthumb-interwork -O2`. Two had only register rows left,
the third only `beq` rows that should land on a lone `b`. All use a never-true test, `if ((u16)(u32)(x) & (0x10000 << k))
...;`, which combine folds and jump2 removes after allocation (see `agbcc-dead-arms-steer-reload-and-prologue.md`).

The source change, and the measured result before and after (scores, the judge used):

All three reached 0 in the app's judge.
- *Two temporaries free r0 and r1* (15 -> 0). The resolve's base sat in r0 and had to be in r2, with the `ldrh` loading
  in place. An arm in the resolve, where the base is live, that needs two values at once:
  `{ u32 a = ((u32 *)&global)[1]; u32 b = ((u32 *)&global)[2]; e = a + b; }`. The temporaries live in one block, so
  local-alloc gives them r0 and r1 before global.c runs, and everything live across the arm conflicts with both.
- *Three temporaries take a parameter's copy off its arrival register* (20 -> 0). A third parameter's copy preferred r2,
  and global.c keeps a register that a conflicting value prefers away from the others, so a pointer that should be in r2
  never got it. An arm with three values live together (`p = a + b + c;`) where the copy is live makes it conflict with
  r2; its preference is dropped and the pointer takes r2.
- After either arm one step of reload's round robin was still off. A random search over `do { } while (0)` ranges and
  never-true arms holding one small assignment found it in 10 s and 71 s.
- *A `beq` onto a lone `b`* (five such rows, 50 -> 0). A never-true call through a type that does not return, after the
  resolve's inner `if`:
  `typedef u32 DeadFn(void); typedef const volatile DeadFn DeadEnd;` and `if ((u16)base & 0x10000) ((DeadEnd *)0)();`.
  Here it replaced the resolve macro's last `if ((u16)(u32)p >> 16) p = 0;`, so one edit to each macro did every site.
  Why it works: the deleted call leaves notes between the `b` and its barrier, and jump2 follows a jump only when the
  barrier is the very next insn (`(use ...)` insns do not count there). See
  `agbcc-dead-noreturn-call-keeps-beq-on-b.md`.

How the search was made fast: compile directly (100 to 170 candidates a second in one process) and compare with a
reference listing made from the near miss and its differing rows, then give only the best to the judge (about 14 a
second). Print rows and the allocation table for a candidate before searching: the search repairs reload rotation, it
did not find the blocker arms.

Failed experiments that would otherwise be repeated:

- A target `bne` over a `b`, where the C gives one `beq` (60, still open). The compiler writes that pair when it
  estimates the distance above 254 bytes, and here the estimate is exactly 254. The dead noreturn call in eight places
  and a label address (`&&label`) taken in a never-true arm in three did not bring it back: `use` insns count zero
  bytes, and jump2 inverts the pair because the label is not kept.
- For that function no insn that counts more bytes than it writes was found that fits. The ones in thumb.md are the
  DImode load, `adddi3`/`subdi3`, some sign-extending loads, `add rN, sp, #n` made from two insns, and the two bytes
  each for a pool's alignment and end.

What is controlled evidence and what is one function:

Each arm shape is one function. The registers were read in the greg dumps and the reason from global.c. The noreturn
call was found by another session, which used it on several functions of the same game; the dump was read on one of
those. The open function is one case, not proof that no C does it.
