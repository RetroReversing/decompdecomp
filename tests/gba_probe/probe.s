@ A GBA ROM for tests/test_gba_emulator.py (CC0): the backdrop is red, green while A is held; each boot adds one to
@ the save's first byte and copies it to EWRAM 0x02000000; DMA3 writes a word to 0x02000100; the BIOS's CpuSet
@ writes one to 0x02000200.
        .section .text
        .arm
        .global _start
_start:
        b       start
        .fill   156, 1, 0
        .ascii  "PROBE       "
        .ascii  "APRE"
        .ascii  "00"
        .byte   0x96, 0, 0
        .fill   7, 1, 0
        .byte   0, 0
        .fill   2, 1, 0
start:
        ldr     r0, =0x04000000         @ DISPCNT: mode 0, nothing on, so the screen is the backdrop
        mov     r1, #0
        strh    r1, [r0]
        ldr     r0, =0x0E000000         @ the save
        ldrb    r1, [r0]
        cmp     r1, #0xFF               @ a blank one
        moveq   r1, #0
        add     r1, r1, #1
        strb    r1, [r0]
        ldr     r0, =0x02000000
        str     r1, [r0]
        ldr     r0, =0x040000D4         @ DMA3: one word, now
        ldr     r1, =word
        str     r1, [r0]
        ldr     r1, =0x02000100
        str     r1, [r0, #4]
        ldr     r1, =0x84000001
        str     r1, [r0, #8]
        ldr     r0, =word
        ldr     r1, =0x02000200
        ldr     r2, =0x04000001         @ CpuSet: 32-bit, one word
do_swi:
        swi     0x0B0000
        ldr     r4, =0x04000000
        ldr     r5, =0x05000000
loop:
        ldr     r0, =0x04000130         @ KEYINPUT, low when pressed
        ldrh    r0, [r0]
        tst     r0, #1
        movne   r1, #0x1F
        moveq   r1, #0x3E0
paint:
        strh    r1, [r5]
        b       loop
        .pool
word:
        .word   0xCAFEF00D
