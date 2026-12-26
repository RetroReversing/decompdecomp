# Matching Game Boy Advance code

The ARM7TDMI runs ARM code (4-byte instructions) and Thumb code (2-byte). GBA games keep most code in Thumb: the
cartridge is 16 bits wide, so Thumb's smaller code runs faster from it. Start-up code, interrupt handlers and some
IWRAM routines are ARM. A function is one or the other; its listing says which.

Calling convention: r0-r3 arguments, r0 return; r4-r11 callee-saved; r12 (ip) scratch; r13 sp, r14 lr, r15 pc.
Thumb uses mostly r0-r7. A Thumb function starts `push {..., lr}` or, when it is a leaf, with no prologue; it
returns with `pop {..., pc}`, or `pop {rN}` + `bx rN` when it must interwork with ARM code.

Reading the code
- Literal pools: a constant or address that doesn't fit an immediate is loaded PC-relative (`ldr r0, [pc, #n]`).
  The words sit after the function, in first-use order. A `bl` is two halfwords; its destination is in the listing.
- `add r0, r1, r2, lsl #2` is `r1 + r2 * 4` (array indexing). `ldrsb`/`ldrsh` are signed, `ldrb`/`ldrh` unsigned:
  they say the field's type. `lsl #24` + `asr #24` sign-extends an s8.
- The ARM7 has no divide instruction and no FPU: `/`, `%` and float arithmetic call the runtime's helpers
  (`__divsi3`, `__modsi3`, `__mulsf3`...). Write the plain operator; the runtime supplies the call.
  The judge links `__divsi3`, `__modsi3`, `__udivsi3` and `__umodsi3` to the game's own copies when their bytes are
  agbcc's or GCC 3.0's libgcc (GCC 3.0's are ARM code: a Thumb caller's `bl` goes to the linker's veneer, `bx pc`,
  and that is where the name links). For any other helper refused as unknown, give the game's routine that name with rename_symbol.
- A BIOS call is `swi #n`. No C compiler emits `swi`, so such a stub is hand-written assembly: decompdecomp sets
  it aside. The project's headers wrap the BIOS functions by name; use the wrapper.
- A branch into the middle of a symbol, or code that returns without having saved the registers it restores, is a
  piece of a function, not one: split or join it rather than writing C for it.
- `get_boundary_evidence(function)` shows the original code around a function's start and end, its literal pool and
  what speaks against the cut (code that runs on, a pool word past the end, bytes nothing reaches). A second
  function inside one is split with `split_function`; an end that is too late is reported with `report_boundary`.
  `split_function` also adds a function the list lacks, Thumb or ARM, at an address outside every listed one.

Matching agbcc
- ARM functions (`arm_func_start` in the listing) are built with `agbcc_arm`: agbcc and old_agbcc only make Thumb. A
  split gives each run of them a compiler range, so drafts and `compile_and_diff` already use it. Its code differs:
  without `-fomit-frame-pointer` a function opens `mov ip, sp` + `push {..., fp, ip, lr, pc}`, and conditions run on
  single instructions (`ldmdbge`, `bxge lr`). Much hand-written ARM (interrupt handlers, mixers, copy loops) has no C:
  a routine that reads r4-r11 before setting them, or moves more than four registers with `ldm`/`stm`, is one.
- Some code was built with `old_agbcc`, the older build of the same compiler: often Nintendo's SDK sound engine (m4a)
  and flash save routines, and some early games. When natural C stays close but registers differ,
  `try_compiler(function, "old_agbcc")`; if it matches, suggest it for that function. `compiler_map` shows which
  parts of the game use which.
- A function the game wrote in C++ is built with `agbcp`: `try_compiler(function, "agbcp")`. Compiler comparisons
  leave it out until the project uses it. Write it as C++, a method as `Class::func_name(...)`.
- Camelot's role-playing games were built with their own patched GCC 2.96 (`camelot-gcc`), not agbcc. The sign is r4
  used as a scratch register: a function that writes r4 across no call without pushing it. Its flags include
  `-fcall-used-r4 -fno-strict-aliasing`; `search_flags` tries each off, as the game's library code (soft floats) is
  built without them. Its sound engine and flash code are still `old_agbcc`.
- Code after the epilogue (`pop {r1}; bx r1`, then a block that ends in `b` back to it, or to the test of a loop whose
  step it is) is GCC 2.96 with `-freorder-blocks`, which no `-O` level turns on. Try it at `-O1` and at `-O2`: `-O2`
  moves a constant arm (or that step) above the compare, `-O1` keeps it.
  When `-O2` is right but for that arm, name `-O2`'s passes at `-O1` (`-O1 -freorder-blocks -fgcse -fschedule-insns ...`,
  the list is in the learnings entry "gba-gcc296-o2-passes-at-o1-keep-the-constant-arm"): only the branch cost changes.
  If only a last `movs r0, r0` is missing, that halfword is alignment: `split_function` at its address.
  A literal pool with `0x0000FFFF` right after the first `bx r1` of a short function, and no `lsls; lsrs` after its call: it returns
  a halfword that C would widen. Give it and the callee a two-byte enum, `typedef enum { NONE = 0xFFFF }
  __attribute__((packed)) Result;` (learnings entry "gba-gcc296-halfword-result-early-pool-is-not-widened"). A fifth
  parameter loaded from the stack only where it is stored: declare it `volatile`.
- Other games were built with a GCC that late too. The sign is r3: a small function loads its first literal into r3
  with r0-r2 free (`ldr r3, [pc, #4]; ldr r3, [r3]; ldr r0, [r3, #0x70]`), where agbcc takes r0. Try `camelot-gcc` with
  `-O2 -mthumb -mthumb-interwork` on the unchanged C in a `compiler_experiments` trial before any respelling.
- Some later games were built with GCC 3.0 (`gcc-3.0-gba`), newer than Camelot's 2.96. Signs: C that `camelot-gcc`
  leaves with only register differences, a stack buffer's address ranked low among the registers, or basic blocks laid
  out as with `-freorder-blocks` without it. Try the unchanged C with `-O2 -mthumb -mthumb-interwork` in a
  `compiler_experiments` trial, then with `-fno-gcse`; drop `-mthumb` for an ARM function.
- A few early games were built with the Cygnus GCC 2.9 that agbcc is rebuilt from (`gcc-arm-000512`): try it on a
  near miss that neither `agbcc` nor `old_agbcc` closes. `alchemy-gcc` is Camelot's GCC 2.96 as the Alchemy
  decompilation builds it; `-mtune=gba` suits only one of its two games, and `search_flags` tries it off.
- Some decompilations patch their compiler, and another game may need the same: `agbcc-2003` (`-f2003-patch`),
  `agbcc_arm_patched` (ARM code only: `-mleaf-no-lr-save`, `-minterwork-return-lr`, `-mno-cond-return`,
  `-mstrict-cross-jump`), and for C++ `agbcp-patched` (`-fprologue-bugfix`), `old_agbcp`, `agbcp_arm_patched` and
  `egcs-gba-cpp`. Try one only on a near miss, after the usual compiler and its flags.
- One Japanese release was built with a changed agbcc (`agbcc-fe8j`): `-mjp-promote` keeps signed `s8`/`s16`
  values sign-extended in registers (`ldrsb`/`ldrsh` loads) where agbcc extends them later. Try it only when that is the difference.
- Declaration order and first use decide register allocation. Reorder before rewriting.
- Narrow types matter: every `u8`/`s16` local or parameter gets truncation shifts after arithmetic; `int` doesn't.
- Loop shape (`for`, `while`, `do {} while`), `if (a) { if (b) }` against `if (a && b)`, and early returns against
  one exit all change the block layout.
- Casts on subexpressions change where truncation happens. Try one more or one fewer temporary.
- Don't write `register u32 x asm("r4")`: the judge refuses any `asm`, so a source that pins a register can't be
  submitted, though pret's decomps use it.

Project conventions (pret style): `gSomething` for globals, `sSomething` for statics, `sub_08001234` for what
nobody named yet. Keep the names the assembly shows, or rename the address first with `rename_symbol`.
