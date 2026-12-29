---
title: libjpeg 6b linked into an N64 game: compile the published files and compare every function word by word
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

An N64 game (Top Gear Rally 2) links the decompressor half of libjpeg 6b in one overlay, in the files' own link order:
jdapimin, jdatasrc, jdapistd, jmemmgr, jdmarker, jdinput, jdmaster, jcomapi, jmemnobs, jutils, jquant2, jdcolor, jdsample,
jdpostct, jddctmgr, jdhuff, jdcoefct, jdmainct, jdmerge, jidctred, jidctflt, jerror. 55 open functions (16 to 345 instructions,
saved bests up to 18665) were exact from the published source, 54 of them with no change to the function's text. None took a pad,
a `volatile` or a profile change.

**How they were found.** One routine recognised means the whole library is there, so don't identify functions one at a time:

1. Compile each published `.c` file whole with the game's compiler and flags.
2. Split its `.text` by the symbol table, mask the fields its relocations write (26 bits for a `jal`/`j`, 16 for `%hi`/`%lo`), and
   compare every function's words with every target function's. Trailing `nop`s are padding.
3. Same opcodes with a few words different on nearly every function is a wrong configuration, not a wrong function. Read the
   differing immediates: a structure offset is a missing or extra field, a small constant stored at `0x14` of the error manager is
   the message enum. Fix the header once and compare again.
4. The target's own words at the masked places give each callee's and table's address, so the names to write are read, not guessed.
   Static tables and callees become the project's `D_`/`func_` externs; error codes become numbers.

**This build's configuration:** `boolean` is `unsigned char`; `MAX_COMPONENTS` 4 (published: 10); `DCT_FLOAT_SUPPORTED`
alone with `IDCT_SCALING_SUPPORTED` (no islow or ifast), `JDCT_DEFAULT` is `JDCT_FLOAT`; one- and two-pass quantizer fields present;
no progressive decoder and no block smoothing in jdcoefct; `max_alloc_chunk` in the memory manager. Plain `char` is unsigned:
jdhuff.c's `char huffsize[257]` must be written `unsigned char` (4 words `lb` for `lbu` otherwise), the one edit to a function's text.

**Telling 6b from 6a** (a tree of one version is often all there is to hand):

- 6b has `client_data` in the common fields, the JFIF version bytes, `marker_list`, and "JFIF extension marker" strings in the ROM.
- The IDCTs test for a zero column with `a == 0 && b == 0 && ...` in 6b, `(a | b | ...) == 0` in 6a: the 6a text gives 339 instructions
  for the 4x4 IDCT where the target has 345. That edit alone made jidctred's three routines and jidctflt exact.
- `decompress_onepass` indexes `output_buf[compptr->component_index]` in 6b, `output_buf[ci]` in 6a (110 of 185 words differ).
- `jpeg_make_d_derived_tbl` takes `isDC, tblno` in 6b and validates the table.
- Trees shipped inside other programs are often trimmed (missing header fields, `jzero_far` as `memset`, `jdiv_round_up` inlined). Restore those
  before concluding that a function was changed.

**The game's own caller** (a palettized JPEG loader, 123 instructions, saved best 1525) was exact at the first compile once written as a
libjpeg client with `struct jpeg_decompress_struct cinfo` and `struct jpeg_error_mgr jerr` as locals. A frame of about `0x2E0` with
calls given `62` (`JPEG_LIB_VERSION`) and `0x1B0` (`sizeof cinfo`) is that caller.

Evidence: every function was judged 0 by the app's judge and recorded as matched. The configuration is one game's; another game's
build may differ in any of those options, so repeat step 3 rather than copying them.
