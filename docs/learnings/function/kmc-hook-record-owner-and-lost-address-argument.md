---
title: A tested global whose address is also the call's second argument is a record's first member
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 47-instruction N64 function that takes an object off a dirty list and puts it back at the head, KMC GCC 2.7.2 `-G0
-mips3 -mgp32 -mfp32 -O2`. The target makes a global's address in `$a1`, loads the word through it (`lui $a1; addiu
$a1; ..; lw $v0, 0($a1); bne $v0, $s0`), and calls in the arm with only `$a0` set. The saved best (315) read the
global as an `s32` and called with one argument.

The source change, and the measured result before and after (scores, the judge used):

`$a1` still holds the address at the `jal`: it is the call's second argument, and the global is the hook record itself,
whose first member is the owner: `if (hook.owner == obj) { insert(obj->next, &hook); }`. App judge: byte-identical.

- saved best 315; the argument alone 435; the record member alone 315; both 0
- m2c's draft (it has the argument) 495; the record member 60; the two list stores in the target's order 0

decomp-repair rule `tested_global_address_missing_argument` (#6349) does both at once. From m2c's draft the library
already reached 0 (`symbol_address_local`, `m2c_field_record_view`).

Failed experiments that would otherwise be repeated:

- The global as a pointer or as a cast `s32` read keeps `lui; lw %lo` for the load, with or without the argument (the cast with it 495).
  An array read at `[0]` or a pointer local set to the address does as well as the record.

What is controlled evidence and what is one function:

One function. Its callee's own matched C takes two arguments, which `signatures.py` reports for the saved best.
