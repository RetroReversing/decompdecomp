---
title: Several loads past 0x7FFF each through their own `addiu $a0, $s1, 0x7FFF` come from the C++ front end, not from any C spelling (IDO)
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

The sign: a function that reads members at 0x8000 and past two or more times, each as `addiu $a0, $s1, 0x7FFF; lw $a0, 0x14CD($a0)`, where
ours loads them all from one shared base, `ori $at, $zero, 0x8000; addu $s2, $s1, $at; lw $a0, 0x14CC($s2)`. Seen on `func_802C8FA0`
(90 instructions, aero-fighters-assaul), whose block copy through `$at` says the back end is IDO 5.3.

Why (read from the ucode `cfe` writes, 5.3's):

- a member **load** is `LOD p; LDC 0x94CC; ADD; ILOD 0`: the sum is an expression, and uopt shares its `p + 0x8000` as soon as there are two;
- a member **store** is `LOD p; ..; ISTR 0x94CC`: nothing to share, so `addiu $at, $s1, 0x7FFF; sb` and `lui $at, 1; addu; swc1` are plain C's;
- an array element's store (`m[3][0]`) is a sum again and is shared, in the target too.

The test: in `cfe`'s ucode for the plain C (1755 under 5.3, 1785 under 7.1), the five loads were rewritten as `LOD p; ILOD 0x94CC`, and IDO 5.3's own
`uopt`, `ugen` and `as1` run on it. All 90 instructions were the target's, registers and order included (relocated words apart). So the C was
right and the front end is not `cfe`.

Forty ways to write a member load were compiled with `cfe` (casts, arrays, nested records, unions, bit-fields, volatile, compound
assignment, comma, conditional): none writes an `ILOD` with an offset. A pointer local read at most twice is folded back into the direct load,
but one read more often, or in a loop, gets a register. Don't search C spellings.

What to do: write the plain C with typed record members, check that only these rows are left, and try `ido-5.3-ncc`, the EDG front end over the
5.3 back end. `func_802C8FA0` and its twin `func_802C9108` are matched under it, judged and linked by the app.

The members must be a record's. A raw read, `*(s32 *)(p + 0x94CC)`, still shares the far base under `edgcpfe`: on the way from the draft of
either function, `m2c_field_record_view` alone took 3193 to 1553. A function with one far load, or with stores only, matches under plain `ido-5.3`.

From m2c's untouched draft, the same scores for both: `m2c_frame_copy_and_header_slots_sized`, `m2c_aligned_memcpy_record_copy`,
`ido_unit_as_ncc_unfolded_double` and `m2c_ido_byte_cursors_loop_frame_bound_indexed` 3193, `m2c_field_record_view` 1553,
`m2c_matrix_address_and_translation_row_elements` 3 (the matrix's address named at each use, its last row as elements 12 to 14),
`ido_sp_declaration_order` 0.

Seven more functions of the game had the sign and all seven are byte-identical under an EDG front end over the 5.3 back end, so the sign
alone was a reliable reason to change profile there. Six are matched in the app under `ido-5.3-ncc` (`func_802B2B64`, `func_802FED98`,
`func_802C815C`, `func_802B23C8`, `func_802FEF48`, `func_802C7938`); `func_802C8A58` is 0 in the isolated judge only, under another profile.

- **A jump table too.** `func_802C8A58` has the unshared far loads, the block copy through `$at` and a jump table. `ido-5.3-ncc` writes its
  switch as a `beq` chain, `mipspro-7.2.1-ncc` gives 250 (no `$at` copy), and the best plain `ido-5.3` C was 1130.
  `mipspro-7.2.1-ido5.3-ncc` gives 0. The selector has to be `s32`: with `u32` this front end makes no table (4230 -> 1880 on the way).
- **Frame order under ncc.** Locals of the function come before the compiler's temporaries, those of a nested block after them. A frame that
  is one word off, or a run of locals shifted together, is a declaration in the wrong scope: sinking seven declarations into their
  blocks took `func_802C7938` from 18 to 0. An unread local takes no frame word.
- **An embedded member's address by itself** (`addiu $v1, $a0, S`, then the store at `K($v1)`) is an inline method of the member; the plain
  store folds it to `S + K`.
- **`if (!f(x)) { continue; } flag = 0;`** in a loop spills the counter and cursor around the call; `if (f(x)) { flag = 0; }` keeps them in
  saved registers (10119 -> 8178 with the loop indexed).
- **A float limit read by one arm just after another arm's indexed load.** In `func_802C7938` the literal `0.04f` gives the same code as
  the original, but the judge scores 1: it takes the `lui $at; addu $at, $at, $s0` of the other arm as an index for the literal's own
  `lui $at; lwc1`, and compares the word after it. The match reads the constant through an `extern f32` instead. Suspect the judge when
  the only row left is such a constant.

The routes from m2c's drafts are the rules of decomp-repair PR #6043.

Nine functions of one game, two of them twins.
