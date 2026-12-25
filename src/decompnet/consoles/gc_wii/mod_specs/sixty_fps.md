# 60 frames per second

GameCube and Wii pacing: the video interface's retrace wait.

---

- A frame ends with `GXCopyDisp`, `VISetNextFrameBuffer`, `VIFlush` and `VIWaitForRetrace`; a 30 fps game calls
  `VIWaitForRetrace` twice, loops until `VIGetRetraceCount` has advanced by two, or waits in a retrace callback
  (`VISetPostRetraceCallback`).
- Many games keep a frame time or a frame-rate divisor for PAL (50) and NTSC (60) support: find it and set it for the
  new rate before looking for per-frame constants.
- Animation in Nintendo's and common middleware's formats is stepped by a frame value that is a float: halving the
  step where the game passes it is often possible in one place.
- Audio runs from the DSP's own interrupt and is not paced by this loop.
- In a C++ game the pacing is usually a method of a system or application class: name it as `Class::method` in the
  mod's patch or hook, as the project's functions are named.
