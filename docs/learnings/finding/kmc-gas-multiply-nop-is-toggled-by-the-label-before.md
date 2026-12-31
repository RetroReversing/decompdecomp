---
title: KMC's assembler toggles its multiply nop on the labels before a function, so a leading mul.s or mult gets one alone and none after another function
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O1/-O2/-O3
evidence: controlled
date: 2026-12-31
---

What the case looked like: `f32 f(f32 a, f32 b) { return a * a * b; }` compiles alone to `nop; mul.s; jr $ra; mul.s`.
With any function before it in the file it is `mul.s; jr $ra; mul.s`, as in the game. The function's symbol is on the
`nop`, so the `nop` counts as the function's first instruction and the right C stood at 100.

The rule (read in the assembler's source, `read_asm` in `gas/input-file.c` of decompals/mips-binutils-2.6): it is not a
pipeline check. The assembler edits the text before parsing it, with one flag, off at the start of the file:

- Flag off: a line that begins in column 0 (a label, a blank line) or is a `mul.s`/`mul.d` turns it on.
- Flag on: a line starting with `mul` or `dmul` gets `nop` in front (the flag stays on only after a `mul.`). Any other
  line starting with a letter turns it off, a label like `f:` too. Directives and `.L`/`$L` labels leave it as it is.

So a function's own label turns the flag on when it was off and off when it was on:

- The file's first function: `gcc2_compiled.:` left it off, `f:` turns it on, a leading multiply gets the `nop`.
- After another function: that one's end label `.Lfe1:` left it on, `f:` turns it off, no `nop`.

Measured on C snippets, the same at `-O1`, `-O2` and `-O3`:

- First instructions that get it: `mul.s`, `mul.d`, `mult`, `multu`, `dmult`, so an integer `return a * b;` too.
  `div`, `div.s`, `add.s`, `sqrt.s`, `mtc1` and `mflo` do not.
- Under `-g` the `nop` is there in both places: the `$LM` line label after `f:` turns the flag on again. A target that
  starts with a bare multiply was therefore not built with `-g`.
- A name that starts with `_` never turns the flag off, so `_f` gets the `nop` in both places.
- Other compilers: the same bytes alone and after a function for IDO 5.2, 5.3, 6.0 and 7.1, SN 2.7.2 and 2.8.1,
  GCC 2.8.1 (Paper Mario, both assemblers), EGCS 2.91.66 and GCC 2.95.1. Only KMC's assembler does this.

What the app does: when a function's own bytes start with a multiply, every compile judged against them, and the file
the export writes, begins with `__asm__("\n.Lafter_function:");` (`toolchains.position_prelude`). It stands for the
end label of the function before and adds no bytes and no symbol. The snippet goes from 100 to 0 and a homemade ROM
with it exports and rebuilds byte for byte, each function in its own file (`tests/test_function_position.py`). A target
that starts with the `nop` was its file's first function and is compiled as before.

Failed experiments that would otherwise be repeated:

- `__asm__("")` and `__asm__(".Lx:")` change nothing: GCC writes a tab first, and only column 0 counts. The text has
  to start with a newline.
- The `nop` cannot be removed by respelling the C.
- A label name starting with a letter turns the flag the wrong way.

What is controlled evidence and what is one function: the rule is controlled (source read, snippets built both ways).
The names starting with `_` are measured but not handled by the app: a function the project calls `_name` keeps the
`nop`, so give it a name that starts with a letter.
