@ Demo Bounce start-up: ROM header, stacks, .data and .bss, the interrupt handler copied to IWRAM, then main in Thumb mode.
@ The header's logo area is left blank (it only matters to the console's boot check). Written for decompdecomp (CC0).
        .section .text.crt0, "ax"
        .arm
        .global _start
_start:
        b       start_vector
        .fill   156, 1, 0               @ logo area (blank)
        .ascii  "DEMOBOUNCE  "          @ title, 12 bytes
        .ascii  "ADBE"                  @ game code
        .ascii  "00"                    @ maker
        .byte   0x96, 0, 0              @ fixed value, unit, device
        .fill   7, 1, 0
        .byte   0                       @ version
        .byte   0                       @ header checksum (filled in by build.py)
        .fill   2, 1, 0
start_vector:
        mov     r0, #0x12               @ IRQ mode stack
        msr     cpsr_c, r0
        ldr     sp, =0x03007FA0
        mov     r0, #0x1F               @ system mode stack
        msr     cpsr_c, r0
        ldr     sp, =0x03007F00
        ldr     r0, =__data_lma
        ldr     r1, =__data_start
        ldr     r2, =__data_end
1:      cmp     r1, r2
        ldrlt   r3, [r0], #4
        strlt   r3, [r1], #4
        blt     1b
        ldr     r0, =irq_handler        @ to IWRAM, where games keep it
        ldr     r1, =0x03000000
        ldr     r2, =irq_handler_end
2:      cmp     r0, r2
        ldrlt   r3, [r0], #4
        strlt   r3, [r1], #4
        blt     2b
        ldr     r0, =0x03000000
        ldr     r1, =0x03007FFC
        str     r0, [r1]
        ldr     r0, =main
        mov     lr, pc
        bx      r0
3:      b       3b
        .pool

@ Acknowledge the interrupt, then call its C handler in system mode, on the game's own stack, as most games' handlers do.
        .global irq_handler
irq_handler:
        mov     r3, #0x04000000
        add     r3, r3, #0x200
        ldr     r2, [r3]                @ IE, and IF above it
        and     r1, r2, r2, lsr #16
        strh    r1, [r3, #2]            @ IF: a 1 clears it
        ldr     r2, =0x03007FF8         @ what the BIOS's IntrWait looks at
        ldrh    r0, [r2]
        orr     r0, r0, r1
        strh    r0, [r2]
        mrs     r0, spsr
        stmfd   sp!, {r0, lr}
        mov     r0, #0x1F
        msr     cpsr_c, r0
        stmfd   sp!, {lr}
        ldr     r2, =irq_table          @ one C handler for each source: vertical blank, horizontal blank, line match
        tst     r1, #4
        ldrne   r2, [r2, #8]
        bne     4f
        tst     r1, #2
        ldrne   r2, [r2, #4]
        ldreq   r2, [r2]
4:      mov     lr, pc
        bx      r2
        ldmfd   sp!, {lr}
        mov     r0, #0x92
        msr     cpsr_c, r0
        ldmfd   sp!, {r0, lr}
        msr     spsr_cxsf, r0
        bx      lr
        .pool
        .global irq_handler_end
irq_handler_end:

@ The BIOS calls the game makes, and libgcc's Thumb helpers agbcc calls.
        .text
        .thumb
        .align  2
        .global vblank_intr_wait
        .thumb_func
vblank_intr_wait:
        mov     r2, #0
        swi     5
        bx      lr
        .global cpu_set
        .thumb_func
cpu_set:
        swi     11
        bx      lr
        .align  2
        .global _call_via_r0
        .thumb_func
_call_via_r0:
        bx      r0
        nop
        .global _call_via_r1
        .thumb_func
_call_via_r1:
        bx      r1
        nop
        .global _call_via_r2
        .thumb_func
_call_via_r2:
        bx      r2
        nop
        .global _call_via_r3
        .thumb_func
_call_via_r3:
        bx      r3
        nop
        .global _call_via_r4
        .thumb_func
_call_via_r4:
        bx      r4
        nop
        .global _call_via_r5
        .thumb_func
_call_via_r5:
        bx      r5
        nop
        .global _call_via_r6
        .thumb_func
_call_via_r6:
        bx      r6
        nop
        .global _call_via_r7
        .thumb_func
_call_via_r7:
        bx      r7
        nop
        .global _call_via_sl
        .thumb_func
_call_via_sl:
        bx      r10
        nop
        .global __gccmain
        .thumb_func
__gccmain:
        bx      lr
