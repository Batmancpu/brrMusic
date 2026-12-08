# Approved brrMusic glass icon family

The master is the user-approved translucent artwork, cropped to its glass tile and encoded at 192px for native launcher density. The renderer preserves its alpha and uses the same image for white, gold, red and dark variants. Dark uses a white note; system-tinted surfaces use an alpha-only traced vector. SVG color exports embed the raster artwork rather than approximating optical effects with unrelated vector gradients. Android launchers control the final adaptive mask and may supply an opaque backing.

Run `python3 -m unittest discover -s fc/branding -p 'test_*.py'`. The existing release overlay generates density assets and icon-picker entries, then restores the upstream checkout.
