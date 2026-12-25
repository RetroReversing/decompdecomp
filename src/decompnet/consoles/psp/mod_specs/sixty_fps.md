# 60 frames per second

PlayStation Portable pacing: the display's vertical blank wait.

---

- A frame ends with `sceGuSwapBuffers` and a wait: `sceDisplayWaitVblankStart` (or its `CB` form), called twice or
  in a loop on `sceDisplayGetVcount` for a 30 fps game. Some games pace with a timer instead
  (`sceKernelDelayThread` to a frame's time from `sceRtcGetCurrentTick`).
- Games ported from the PS2 often keep a frame time value; set it for the new rate where it is chosen.
- The audio threads block on their own output calls and are not paced by this loop.
