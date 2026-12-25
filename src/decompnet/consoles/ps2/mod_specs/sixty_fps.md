# 60 frames per second

PlayStation 2 pacing: the vertical blank and field or frame mode.

---

- The main loop waits for the vertical blank with the SDK's `sceGsSyncV(0)`, a semaphore signalled from a vertical
  blank interrupt handler (`AddIntcHandler` with `INTC_VBLANK_S`), or a count of blanks kept by that handler; a game
  at 30 fps waits for two.
- Many PS2 games run interlaced, drawing a half-height field each blank or a full frame every two. Changing the
  wait alone can leave the picture showing the wrong field: check how the display buffers are swapped
  (`sceGsSwapDBuff` and the odd/even argument) and keep that in step.
- Games written for both NTSC and PAL usually have a frame time value already (1/60, 1/50, 1/30); set it for the new
  rate where it is chosen.
- The sound driver runs on the IOP and is not paced by this loop.
