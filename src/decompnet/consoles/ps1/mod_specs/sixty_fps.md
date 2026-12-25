# 60 frames per second

PlayStation pacing: VSync and the draw and display environments.

---

- A frame ends with `VSync(n)` and a swap of the draw and display environments (`PutDrawEnv`, `PutDispEnv`), often
  after `DrawSync(0)`. `VSync(0)` waits for the next vertical blank, `VSync(2)` for two (30 fps); some games loop on
  `VSync(-1)`, which returns the count, until enough have passed. A vertical-blank callback (`VSyncCallback`) may
  count frames for the game.
- Ordering tables are built once a frame and the GPU needs the frame's time to draw them: a scene that took two
  blanks to draw on the console will not fit in one. Say in the summary that the gain is for a port or an emulator
  with a faster GPU.
- Movement is in fixed point, per frame, nearly everywhere, and animation data (TMD/HMD sequences, the game's own)
  is stepped per frame. Running the update every second frame and drawing every frame is usually the change that
  keeps the speed.
- Sound (`SsSeqCalledTbyT` or a tick callback) is driven from the vertical blank and must be left alone.
