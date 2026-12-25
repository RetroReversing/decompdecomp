# 60 frames per second

Nintendo DS pacing: the wait for the vertical blank, and 3D that swaps once per wait.

---

- A frame ends with `OS_WaitVBlankIntr` (or `SVC_WaitVBlankIntr`), and a 3D game calls `G3_SwapBuffers` before it:
  the 3D engine shows a new picture only after a swap. A 30 fps game waits for two blanks, or runs its update on
  alternate blanks.
- The geometry engine has a polygon and vertex limit per frame; a scene that needs both screens in 3D alternates
  them with the display capture and can only reach 30 on the console. Say which screens the mod changes.
- Positions are fixed point (`fx32`) and per frame. Games built on Nintendo's libraries step animation with a frame
  value in `fx32`: halve the step where the game passes it.
- The functions are the ARM9's; sound runs on the ARM7 and is not paced by this loop.
