/* Demo Bounce's interrupt handler in C, for the native port: the console's is assembly (crt0.s). It is called as a function, so it
 * has no processor mode to change. Compiled with the game's header. Written for decompdecomp (CC0). */
void irq_handler(void) {
    u32 came = REG32(0x200);
    u16 now = came & came >> 16;

    REG16(0x202) = now; /* IF: a 1 clears it */
    *(volatile u16 *)0x03007FF8 |= now; /* what the BIOS's IntrWait looks at */
    irq_table[now & 4 ? 2 : now & 2 ? 1 : 0]();
}
