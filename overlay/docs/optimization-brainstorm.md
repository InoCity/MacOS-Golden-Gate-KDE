# Local performance notes

Changes in this fork that keep the theme light without changing its look.

- **Lazy Control Center content.** `ControlView` is built by a `Loader` on the
  first open instead of at shell startup. Models for network, battery, power
  profiles and media stay unloaded until needed. The view loads before the
  opening backdrop measures the popup.
- **Lazy status popup pages.** Wi-Fi, battery and Bluetooth load their page on
  the first open (`StatusMenuPopup.prepareOpen()`), called before the popup
  backdrop measures its size. The first open relies on the reveal animation
  instead of a second page fade.
- **Still backplate during page fades.** `StatusMenuPopup` no longer slides its
  surface with the page opacity, so `surfaces` does not recompute every frame
  during a section change.
- **Calendar refresh only on date change.** The notification calendar timer
  still checks every 30 s, but rebuilds its grid only when the day changed.
- **Artwork layers only while shown.** `MediaView` enables the cover and mask
  layers only while the popup window is visible, saving offscreen textures
  while Control Center is closed.
