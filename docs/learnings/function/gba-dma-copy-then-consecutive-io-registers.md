---
title: GBA DMA3 copy then a run of consecutive I/O registers: DMA macro block, plain register addresses
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 90-instruction Thumb function: a DMA3 copy from a fixed work-RAM address to OAM (`str`, `str`, `str`, then
`ldr r0, [r1, #8]`), `subs r1, #0xb4`, then eight halfword stores to consecutive registers with `adds r1, #2`
between them. The `subs`/`adds` are agbcc turning consecutive constant addresses held in one hard register into
arithmetic, so no cursor variable is needed.

Source that matched: a volatile block `vu32 *dmaRegs` with `dmaRegs[0..2]` written and `dmaRegs[2];` read back, then
`*(vu16 *)0x04000020 = a;`, `*(vu16 *)0x04000022 = b;`, ... each with its own constant address. A `u16 *reg` cursor
with `*reg++` put the cursor in r0 and the values in r1 (scores 2110 to 2255 whenever a value was kept in a local).

From the m2c draft: `m2c_value_temporaries_readback` (2670 -> 1620), then `gba_dma_register_block_constant_base`
with its fixed-source site (decomp-repair #5526) -> 0 under the app's judge.
