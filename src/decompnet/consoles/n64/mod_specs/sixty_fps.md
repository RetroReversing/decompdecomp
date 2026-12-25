# 60 frames per second

N64 pacing: the retrace count, the scheduler and the frame buffer swap.

---

- A frame is paced by retraces of the video interface. Look for the game's main loop receiving retrace messages
  (`osRecvMesg` on the queue `osViSetEvent` was given, whose last argument is how many retraces pass between
  messages), for a scheduler in the style of libultra's `osCreateScheduler` / `osScGetCmdQ`, and for a loop that
  counts retraces before `osViSwapBuffer`. A count of 2 is 30 fps and 3 is 20 fps.
- Many games measure how many retraces the last frame took and scale by it (a global often read as an integer of
  1, 2 or 3, or its float). Where there is one, pacing at 1 and letting that value be 1 keeps the speed right for
  whatever multiplies by it; what ignores it still needs finding.
- The audio thread runs from its own retrace messages and must be left alone.
- The RSP and RDP have to finish a frame in one retrace for this to show: say in the summary that the gain is for a
  recompiled or native port, and that on the console or an accurate emulator the scene may not keep up.
- `watch_in_emulator` shows what a function is called with and which code writes an address, on the user's ROM: use
  it to confirm the pacing function and the frame-count global before changing them.
