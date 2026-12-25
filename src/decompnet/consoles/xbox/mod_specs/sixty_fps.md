# 60 frames per second

Xbox pacing: the presentation interval of the Direct3D device.

---

- The frame rate is set by the presentation interval in the `D3DPRESENT_PARAMETERS` given to `CreateDevice` or
  `Reset` (`FullScreen_PresentationInterval`: one, two or three refreshes) and by `Present` or `Swap`. Some games
  also wait themselves, on `KeQueryPerformanceCounter` or `timeGetTime`.
- Find the game's function that fills the present parameters and hook or patch that; a Direct3D or kernel call
  linked from the XDK is not the game's to replace.
- Most Xbox games scale by a measured frame time; check what is stepped by a fixed amount anyway.
