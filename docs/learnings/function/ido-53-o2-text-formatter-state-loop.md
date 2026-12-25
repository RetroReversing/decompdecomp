---
title: IDO 5.3 -O2 variadic text formatter (a character state loop) whose m2c draft is nested ifs, gotos and split cursors
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- `aero-fighters-assaul/func_8021EDB0` (0x8021EDB0, 253 instructions; an on-screen printf: flags, a width, a precision, then five conversions; the app
  renamed it `drawTextFormatted` after the match).
  Recorded under `ido-7.1`; its own profile is now `ido-5.3 -O2`.
- Its sibling `formatText` formats into a caller's buffer with the same loop: the matched C with the buffer as the first parameter and no
  draw call is exact there too, under `ido-5.3` only (120 under 7.1).
- `move $a3, $v1` after every `lbu $v1` (one `u8` character the compiler keeps twice), three flags loaded from the frame before the loop and
  stored after it (locals nothing sets first), and a digit loop with two stepped cursors (`sb $v1, 0($v0)`; `lbu $v1, 1($a1)`).

The source change, and the measured result before and after (scores, the judge used):

- Saved best 8752 after many attempts tuned from the draft. Typed C from the target: 2672 at the first compile (7.1), then:

| edit | ido-7.1 | ido-5.3 |
|---|---|---|
| the character `u8`, stored by its own name, not `fmt[i]` | 1662 | 1371 |
| `va_arg` in a local before the call, the state cleared after it, `for` with a subscript for the string | 955 | 675 |
| `c = fmt[++i]; j++;` in the digit loops | | 635 |
| the state cleared after the string loop | | 370 |
| the output position stepped in the `for` header before the index | | 360 |
| the string's index a local of its own | | 120 |
| `i = 0; c = fmt[i]; pos = 0;` (the first character read before the position is cleared) | 280 | 0 |

- 5.3 keeps the address-taken output position across the byte store (`lw $t8; addu; sb; addiu $t0, $t8, 1`); 7.1 reloads it (`lw` twice).
  No spelling removed the reload under 7.1. A single `lw` round `buf[pos++] = c;` on a local array is a sign of 5.3 (through a pointer parameter both reload).
- From the untouched drafts by the library, every step better than the last (decomp-repair #5766, seven rules after #5743's
  cursor rule):

| step | func_8021EDB0 | formatText |
|---|---|---|
| m2c's draft | 16509 | 16408 |
| `m2c_variadic_split_cursor_va_arg` | 7969 | 8967 |
| `m2c_byte_read_and_copy_one_local` | 6963 | 8037 |
| `m2c_character_run_goto_loop_while` | 3230 | 3425 |
| `m2c_call_slot_clear_after_call` | 2615 | 171 (last but one) |
| `stack_array_extent` | 2505 | |
| `m2c_string_append_index_loop` | 1939 | 817 |
| `m2c_text_state_loop_while_breaks` | 658 | 1611 (before the string) |
| `m2c_loop_character_trailing_call_argument` | 190 | |
| `ido_text_formatter_home_order` | 0 | 0 |

Failed experiments that would otherwise be repeated:

- Storing `fmt[i]` instead of the character: 2715 to 2825. A cast on the store (`((u8 *) &buf)[pos] = c`) makes 5.3 reload the position too
  (188 -> 588 at that step): the buffer itself has to be `u8`.
- `pos++`, `pos += 1` and `buf[pos], pos++` compile the same, and so do `j++` and `for (..; j++)`.
- One index shared by the digit loops and the string: the string's pointer takes `$a3` (140).
- The loop without the two buffers declared as arrays scores worse than the gotos (5299 -> 6942): size the buffers first.

What is controlled evidence and what is one function:

- The rules take both untouched drafts to 0 under `ido-5.3`; the 7.1 column and the position reload are this one function's.
