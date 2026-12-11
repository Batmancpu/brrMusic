## Zenith 16.2.9

### Bug Fixes
- **Rockly Flow:** Fixed the extended blur being dropped for very dark canvas clips. The blur now stays in place on these clips, so the Now Playing backdrop blends into the interface the same way as on brighter canvases.

## Zenith 16.2.0

### New Features
- **Rockly Flow (Beta):** Introduces an Apple Music-inspired blur experience with a completely redesigned Now Playing backdrop. The album canvas hero now features an extended blur layer that seamlessly blends into the surrounding interface. Artist and album headers feature progressive scroll-based blur, while the extension smoothly fades out when transitioning into the mini player. Tracks without canvas support retain the legacy mesh cover transition.
- **Replay:** Completely redesigned with an Apple Music Replay-inspired interface, featuring a glass-style header, a period selector (All Time by default), monthly tabs, and a vertical genre breakdown with animated progress bars. Yearly Replay now becomes available at the end of each year, following Apple Music's release schedule.
- **Replay Stories:** Redesigned the introductory story experience. Each story clip now starts at the most relevant part of the track and remains synchronized with its corresponding card. Low-bitrate story audio is downloaded once and stored locally for subsequent playback. Added a dedicated progress indicator and animated equalizer to communicate audio playback and download states.
- **Highlight Reel:** Introduces a new pill-shaped button on the Replay page, featuring a clear preparation status and real-time audio download progress.
- **Top Picks:** The latest yearly Replay card is now prioritized as the first item in Top Picks, featuring a fluid, animated background.
- **Artist Signatures & Album Logos:** Added support for uploading custom artist signatures and album logos in PNG, SVG, and GIF formats. The upload interface includes a live in-app preview with zoom and pan controls, automatic background removal, and customizable button colors through manual selection or HEX input. Also introduces an Apple Music-inspired logo mode and a full album preview featuring the Apple-style motion cover experience.
- **Artist Pages:** Interface accents, the mini player's next-track button, and in-app notifications now dynamically adapt to the artist's Apple Music or community logo colors.
- **Canvas Providers:** Added Boidu and m8tec as new canvas providers. The debug panel now displays the complete origin information for each canvas.
- **Automix Analysis:** Track analysis is now shared through a server-side cache. Previously stored local analyses are automatically uploaded once, while Nerd Stats now provide detailed information about the analysis source and whether the results are partial or complete.
- **Liquid Glass:** Added specular rim lighting across popups, alerts, and audio cards. Glass presets can now be shared using clipboard-generated codes. Also introduces a shader-free mesh warp fallback for fluid cover transitions.
- **Navigation Bar:** Liquid Glass animations are now consistent across both glass and non-glass modes. Added a dedicated search morph transition and an option to preserve the glass effect outside the navigation bar when Liquid Glass is disabled.
- **Mini Player:** In non-glass mode, the mini player now uses the same animation as Liquid Glass, so expanding, minimizing, and docking behave consistently regardless of the selected style.
- **Queue & Menus:** Added a long-press popup for previously played tracks. The song actions menu has also been reorganized into two sections: Main and More.
- **Home:** Fresh installations now start with a curated default arrangement for Home and Library rows. The Reset to Default option restores the original layout.
- **Device Support:** Added "armeabi-v7a" compatibility with ABI-specific split APKs.

### Improvements
- Improved library loading performance. Local file metadata is now cached and processed in parallel, allowing local tracks to appear immediately while remaining content loads in the background.
- Cached canvas clips now appear instantly without briefly displaying the static album artwork.
- Refined Replay card animations for smoother transitions and more responsive motion.
- Improved light theme contrast across the navigation bar, mini player, and top pill.
- Increased the artist header signature size and improved album logo rendering with full-width scaling and a taller height limit.
- Refined album page button colors for a softer appearance. Missing logo colors are now automatically rechecked after three minutes.
- Improved player controls and artwork scaling to accommodate both shorter and taller screen dimensions.
- Fine-tuned canvas fade behavior and default Apple Music canvas settings.

### Bug Fixes
- **Playback:**
  - Fixed an issue preventing the system equalizer from launching reliably.
  - Fixed duplicate entries when continuation tracks are inserted into a shuffled queue.
- **Canvas:**
  - Excluded canvas cache files from application backups.
  - Optimized buffering limits and enabled a larger heap configuration to reduce out-of-memory crashes.
  - Fixed canvas playback position restoration when navigating between pages.
  - Fixed portrait-oriented artist clips not maintaining top alignment.
- **Automix:**
  - Fixed backdrop blur inconsistencies and visible cover edges during canvas transitions.
  - Added a clear playback status when the upcoming track contains video content.
- **Replay:**
  - Fixed crashes caused by duplicate album entries.
  - Fixed story audio continuing to play when the app moves into the background.
  - Fixed story pages occasionally becoming stuck or misaligned.
  - Fixed hard edges appearing when dragging recap stories.
  - Fixed layout flickering and unexpected shifts when switching between Replay periods.
- **Artist & Album Pages:**
  - Fixed artist pages failing to open when a credit name extends beyond the channel name.
  - Improved artist matching when Apple Music artist names differ from page names.
  - Fixed album page accent colors not following the active canvas artwork.
- **Navigation Bar:**
  - Fixed the mini player occasionally becoming stuck during inline and expanded transitions.
  - Fixed active tab icons and tint colors not properly following the navigation indicator shape.
- **Other:**
  - Expanded crash reports with additional diagnostic information, including memory usage, root cause details, and main thread information.
