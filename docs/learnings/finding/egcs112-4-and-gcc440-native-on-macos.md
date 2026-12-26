---
title: The original EGCS 1.1.2-4 and GCC 4.4.0 run natively on macOS, and EGCS's assembler needs a forward memcpy
kind: finding
compiler: gcc-egcs-1.1.2-4, gcc-4.4.0-n64
evidence: controlled
date: 2026-12-26
---

Both packs are Linux programs. A Mac now builds them at install from the sources the originals were built from
(`toolchains._build_egcs_1_1_2_4`, `toolchains._build_gcc_4_4_0`) and keeps the originals' own headers, specs and
libgcc. No N64 pack needs the Linux VM on a Mac any more.

The assembler of EGCS 1.1.2-4 (binutils 2.9.5, 19991011):

- For a load or store relative to a register from a symbol that turns out not to be near `$gp` (a switch's
  `lw $3,$L16($2)`), it moves 12 bytes over a place 8 bytes earlier with `memcpy`. That worked while `memcpy` copied
  forwards. The SSSE3 copy of the 32-bit glibc the Linux pack runs with doesn't: the `lui` came out as the `lw` that
  follows it (`8c630000` with a HI16 relocation, for `3c030000`).
- 53 of 448 objects had such an instruction. So a switch, or an indexed global, could be impossible to match with this pack
  on Linux, WSL or the VM. With glibc's plain copy (`GLIBC_TUNABLES=glibc.cpu.hwcaps=-SSSE3,-SSE2`, now in the pack's
  command) the original writes the right one, and the native build's bytes.

EGCS 1.1.2-4 from source:

- decompals/mips-gcc-egcs-2.91.66 is EGCS 1.1.2 with Red Hat's MIPS patches, as the original is, and then additions of
  its own. Unnamed structs are the ones that matter: a `struct { ... };` member takes room there and none in the
  original. The build takes the C front end from the EGCS 1.1.2 release and removes `-mabi=` and `-irix-symtab`.
- Its assembler's repository is taken at the last commit before register names and `.aent` were added.

GCC 4.4.0 from source:

- Its assembler is the binutils snapshot of 2009-09-04 (`binutils-2.19.51.tar.bz2` at sourceware.org).
- GCC's configure has to find that assembler, linker and `readelf` for the target: without them it left out
  `.gnu_attribute` and the `.cfi_*` directives, and every object differed.
- GMP 6.2.1 and MPFR 4.1.0, which the original says it was built with.

Apple arm64 only: both declare the generated insn functions as `rtx (*) (rtx, ...)`, though they take fixed arguments.
Variadic arguments go on the stack there, so every compile crashed in `copy_rtx_if_shared` or `mark_jump_label_1`. The
same type is in `move_by_pieces_1`, `clear_by_pieces_1` and `store_by_pieces_2`, which only some block copies reach.

Controlled, against the original programs, on homemade C (random functions, floats, switches, 64-bit arithmetic,
structs, inline assembly, a `.s` file) with ten sets of flags each:

| Pack | Jobs | Identical object files | Refused by both | Code differs |
| --- | --- | --- | --- | --- |
| `gcc-egcs-1.1.2-4` | 530 | 448 | 82, with the same messages | 0 |
| `gcc-4.4.0-n64` | 530 | 451 | 79 | 0 |

`-g` objects name their folder, so both compilers ran in folders of one name for those (45 each). The original EGCS ran
with the forward copy for those and for the 53 objects above. Not checked: a physical Intel Mac, and the new Linux command on physical
Linux or WSL (it ran in an emulated x86 Linux with the WSL runtime's glibc 2.41).

The install compiles a small file and refuses a build whose object isn't the original compiler's, byte for byte.
