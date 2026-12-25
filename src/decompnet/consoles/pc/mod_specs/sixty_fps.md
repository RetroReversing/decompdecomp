# 60 frames per second

Windows games: a frame limiter in the game's loop, or logic tied to the display's refresh.

---

- The limit is in the game's main loop: a wait on `timeGetTime`, `GetTickCount` or `QueryPerformanceCounter` until
  a frame's time has passed (33 ms for 30 fps), a `Sleep` of the remainder, or a presentation interval of two in the
  Direct3D present parameters (`D3DPRESENT_INTERVAL_TWO`) or `IDirectDrawSurface::Flip` waiting for the blank.
- Many PC games already scale by a measured frame time; then the limiter is the whole change. Check what is stepped
  by a fixed amount anyway (physics with a fixed step, scripted sequences, mouse smoothing).
- A game whose logic runs once per presented frame runs faster on a faster display: for those, keep a fixed update
  rate with an accumulator and draw every frame.
- Functions here are the game's own x86 code, found by Ghidra: an imported Windows or Direct3D call is not a game
  function to patch. Hook or patch the game's function that makes the call.
