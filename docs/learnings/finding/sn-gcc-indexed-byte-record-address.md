---
title: Indexed byte-record addresses change offset placement in SN GCC
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: controlled
date: 2026-12-11
---

Two N64 routines staged an address before passing the loaded word to another
function. Both saved candidates took the address of an element in a generated
record view. That view consisted of a byte-array pad followed by an array of
fixed-width byte records. Both candidates scored 5.

Derive the offset from the pad and the stride from the record width. The
following examples use fictional identifiers and offsets.

```c
word = (s32 *) ((u8 *) object + (index * 4) + 0x14);
send((*word));
```

The first routine reached 0 with that form. The second needed the offset at
the sole use of the staged address and reached 0 with this form.

```c
word = (s32 *) ((s32) object + (index * 4));
send(M2C_FIELD(word, s32 *, 0x24));
```

Both scores come from the ROM judge. Each comparison holds the toolchain,
flags, surrounding C and target fixed. The changes control where the source
attaches the constant displacement. The two cases establish that this can
affect the output, while the responsible compiler pass remains unverified.
