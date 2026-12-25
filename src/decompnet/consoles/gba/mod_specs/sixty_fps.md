# 60 frames per second

Game Boy Advance pacing: the wait for the vertical blank.

---

- The display refreshes 59.7 times a second and most games already run at it. One that does not waits for more than
  one vertical blank a frame: a loop around the BIOS call `VBlankIntrWait` (`swi 5`), or a main loop that runs the
  update only when a counter set by the vertical blank interrupt reaches 2.
- A game drops to 30 because its update does not fit in a frame on the handheld's processor; in a native port it
  does. Say in the summary that the gain is for a port.
- Positions are fixed point and per frame throughout; object attribute memory and scroll registers are written once
  a frame. Running the update every second blank and writing the display every blank needs something to draw in
  between: where the game has nothing to interpolate, halving the per-frame amounts is the change.
- The sound engine (m4a's `m4aSoundVSync` and `m4aSoundMain`) is called from the vertical blank and the main loop:
  it must still run once a blank.
