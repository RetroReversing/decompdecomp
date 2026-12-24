---
title: agbcc: r8 or r9 saved without r7 means the values were allocated inside one basic block (a handle resolve with no visible branch)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

Nine functions of one GBA game push `r8` (some also `r9`) and never touch `r7`, under the project's `old_agbcc
-mthumb-interwork -O2`. It is **not** another compiler, `-ffixed-r7` or a frame-pointer setting.

The rule, from the compiler's source: `local-alloc.c` (`find_free_reg`) excludes every eliminable register,
`FRAME_POINTER_REGNUM` included, which is `r7` in `thumb.h`. agbcc has the same lines. So a pseudo that lives in one
basic block can never get `r7` from local-alloc: a crowded block gets `r4`, `r5`, `r6`, then `r8`, `r9`. Only global
allocation gives `r7` (values that cross blocks, or ones local-alloc could not place).

- Four of the nine were already matched in plain C: single-block functions (memory fills and record setup, a
  forwarding call with shifted arguments). Nothing to explain there.
- The other five open with the relocated-handle resolve (`h = *slot; base = *anchor; cmp h, #0; beq; ldrh h, [h];
  adds h, h, base`). Their ROM bytes have a branch, but their registers are a one-block function's.

The source change, and the measured result before and after (scores, the judge used):

Written with the resolve as a **GNU inline asm statement that holds its own branch** (the compiler then sees one
instruction and no block boundary), all five are identical to the ROM, instruction for instruction, under the stock
flags, with ordinary typed C around it:

    asm("cmp %0, #0\n\tbeq 1f\n\tldrh %0, [%0]\n\tadd %0, %0, %1\n1:" : "=l"(h) : "l"(base), "0"(h));

Measured by assembling `old_agbcc`'s output and comparing it with the target bytes, every relocation's destination
checked against the ROM word. **Not by the app's judge**, which refuses inline assembly ("matches must come from C"),
so nothing was submitted and no function is matched by this. Saved plain-C bests of the same five were 665, 1370,
1290, 1725 and 1290 after hundreds of attempts; a 100-instruction-or-less function in this family needed only the
struct and the calls written once with the asm resolve.

The likely reading is that the game's own headers had such a macro for dereferencing a handle. That is an inference
about the original source: what is measured is that the bytes follow from it. No C `if` can do the same, since every
C condition is a jump in RTL before allocation and `thumb.md` has no instruction pattern with an internal branch.

Failed experiments that would otherwise be repeated:

- `-ffixed-r7` lowers some scores (one function 1290 to 970) by pushing the value out of `r7`, and raises others
  (another 1905 to 2380). No exact result. A matched sibling in the same address range pushes `r7` and `r8`, so the
  file was not built with it.
- `agbcc` instead of `old_agbcc`, `-O1`, `-fno-omit-frame-pointer`: no exact result on the two smallest.
- A sweep of all 1,093 saved sources of the game under `old_agbcc` with `-dg`: only the four matched single-block
  functions give `r8`/`r9` without `r7`; reload spilled `r7` in 24 and every one of those still pushed it.
- Spelling the C resolve differently (hundreds of forms across several agents).

What is controlled evidence and what is one function:

The local-alloc rule is read from the compiler source and agrees with its `-dl -dg` dumps. The asm form is exact on
five functions of one game. It has not been tried on another game. Plain-C resolves do match other functions of the
same game (the one matched sibling checked, which pushes `r7`, is exact with the asm form too, so it does not tell them apart).

What to do with a function like this: if it pushes `r8`/`r9` but not `r7` and has a null-checked `ldrh`/`adds` resolve,
do not keep respelling it. Note this entry and move on until the project decides whether such a macro may appear in
matched source.
