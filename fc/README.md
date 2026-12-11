# brrMusic source and release maintenance

**Repository:** Batmancpu/brrMusic. **Upstream:** rezapranata089-bit/Zenith.

## Single permanent main branch

The tested brrMusic code is materialized on main. Historical FC overlay scripts and approved assets are retained for provenance and targeted future adaptations; do not run the original non-idempotent overlays a second time on materialized source. The release workflow is .github/workflows/brrmusic-main-release.yml. It checks upstream on main pushes or manual workflow dispatch (no timer), following upstream main and using its latest stable release for the version series. All upstream commits are included in the candidate's Git ancestry. Upstream-only publishing/mapping workflows and unavailable private Apple blur integrations are not enabled in this public fork.

The runner merges in a local candidate commit. Only the known upstream numeric Gradle version declaration and upstream-only workflow conflicts may be reconciled automatically. Other conflicts block the build. Public fallback adaptations preserve ordinary deep links when the upstream private module is absent. The exact candidate tree is compiled, unit-tested, assembled, verified and signed before main promotion; the publish job checks main has not changed, then uploads and verifies the draft by numeric release ID before publishing. On a publication error, rerun the failed publish job using the retained verified candidate.

## Upgrade contract

- Application ID com.spotify.music; permanent existing signing certificate; strictly increasing Android versionCode.
- APK brrMusic-v<version>.apk, one universal signed package. Obtainium: https://github.com/Batmancpu/brrMusic .
- Folder-only SAF access, existing preference and download URI keys, six approved launcher aliases and existing audio integration preserved.
- Main contains customized app and shared source, not raw Zenith source. For feature edits, change and test the materialized implementation; editing an archived overlay config does not reapply it.
- FC_SIGNING_KEY_PASSWORD is used only by the signing step. Never replace the existing encrypted signing-key.p12 or certificate record.
- A release requires actual previous APK identity verification, production unit tests, signed APK verification and artifact digest matching. Physical-device tests remain a separate requirement.
- The one-time branch archive records exact former tips in fc/branch-archive.tsv and archive/ tags before deletion. Experimental branch history is retained without merging retired experiments into production.
