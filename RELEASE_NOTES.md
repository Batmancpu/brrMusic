## Zenith 16.3.5

### New
- **Made for You:** New mix cards (Your Essentials, New Music, Heavy Rotation), a Playlists Made for You row, a redesigned Replay card, and Apple Music-style mix pages with a save button and update label.
- **Rockly Flow:** Scroll parallax and blur on mix, Liked, folder, and Most Played pages.
- **Album customization:** Color wheel picker, local album logos, a long-press logo carousel, and a panel that collapses into a floating circle.
- **Player:** Smoother mini player to full player transition (Swift animation mode), a larger volume slider, and a global lyrics timing offset.
- **Local artists:** Use the first song's artwork, and songs are grouped by album.
- **Popups:** Artist popup from player credits, an iOS 26-style audio output popup, and "show all" arrows on Home and New shelves.
- **Support:** Donation links replaced with SociaBuzz, Ko-fi, and PayPal.

### Appearance
- iOS 27 Liquid Glass is now the default, with theme-aware glass edges.
- Neutral Apple Music-style glass for menus and player popups, including dark theme.
- Play and Shuffle buttons on mix pages are tinted with the artwork accent.
- New audio output icons (headphones, buds, phone).

### Performance
- Liked Music appears instantly from cache and refreshes in the background.
- Heavy processing moved to Rust: equalizer, DAC resampler, transition filters, PCM downmix, and Rockly Flow swirl.
- M4A tagging is now streamed, and startup is faster.
- All downloaded tracks show at once and are verified afterwards.
- Faster stream resolving: IPv4-only host resolution, quick failover when a googlevideo server is unreachable, and stale connections no longer stall playback.

### Bug Fixes
- Popup text and icons are now readable in light mode.
- Made for You cards snap cleanly when swiped, and saved mixes no longer duplicate.
- Artwork now shows correctly on the lock screen and media notification for local music.
- Song cache: MP3, Ogg, AAC, WAV, and E-AC-3 files stay cached, and the mobile data quality ceiling is no longer overridden.
- Reduced banding in the Rockly Flow backdrop and fixed player layout jitter.
- Smoother backdrop and canvas transitions when changing tracks or mixes.
- Fixed a VerifyError crash on the Now Playing screen in release builds.
