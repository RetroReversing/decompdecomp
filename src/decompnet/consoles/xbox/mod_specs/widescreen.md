# Widescreen (16:9)

Xbox projection: the dashboard's widescreen flag, which games may already read.

---

- The console has a video setting games read with `XGetVideoFlags` (`XC_VIDEO_FLAGS_WIDESCREEN`). A game that reads
  it has a 16:9 path: making it run always is the mod.
- Otherwise the projection is built with `D3DXMatrixPerspectiveFovLH` or the game's own matrix code from a constant
  aspect: change it where the camera passes it, and widen the game's frustum culling with it.
