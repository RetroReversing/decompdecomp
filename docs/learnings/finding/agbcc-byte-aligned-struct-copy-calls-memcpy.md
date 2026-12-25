---
title: A small local array filled by memcpy is an initialised array, or a packed struct when its bytes are an extern (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

What the function looked like: a GBA screen function whose prologue calls `memcpy` once per small stack buffer with a
constant size (`ldr r1, =0x08...; mov r0, sp; movs r2, #9; bl memcpy`), for texts of 2 to 10 bytes and for tables of
22 halfwords.

What decides it: the alignment of the copied object. A plain struct is rounded up to a word on Thumb, so its copy is
expanded inline (`ldmia r0!, {r2, r3, r4}; stmia r1!, {r2, r3, r4}`, 12 bytes for a 9-byte member) and its stack slot is
rounded too. An object of alignment 1 is copied by a `memcpy` call with its exact size. Compiled side by side:

- `typedef struct { u8 s[9]; } A; A x = a;`: inline, 12 bytes
- the same struct with `__attribute__((packed))`: `memcpy`, 9
- `u8 x[9] = "abcdefgh";` and `u8 x[] = "abcdefgh";`: `memcpy`, 9

So the original is most likely an initialised local array. When the bytes have to stay an extern (their address is
fixed and the draft may not carry the data), a packed struct assignment gives the same code:
`typedef struct { u8 s[9]; } __attribute__((packed)) Str9; Str9 text = D_08......;`

Measured: a 1,974-instruction and a 1,770-instruction function (3,624 bytes with its literals) are byte-identical with
packed structs. The second with the attribute removed: 3,656 bytes, 1,729 of 1,812 halfwords differ.

What is controlled evidence and what is one function: the four-line comparison and the removal are controlled; that the
original source was an array initialiser is a guess.
