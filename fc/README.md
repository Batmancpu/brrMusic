# brrMusic source and release maintenance

**Repository:** Batmancpu/brrMusic. **Upstream:** rezapranata089-bit/Zenith.

## Single permanent main branch

The tested brrMusic source is materialized on main. Original integration scripts are retained for provenance and must not be reapplied to materialized source.

GitHub Actions checks upstream every three hours at minute 17 UTC. The lightweight check queries commit counts before downloading source or starting Gradle. At one new upstream commit, the build runner merges and validates successive small batches; an indivisible upstream merge may exceed one commit. Automatic APK publication occurs at 50 newly reachable upstream commits since the last successfully published APK. After each successful automatic sync/release, a continuation job rechecks the live upstream checkpoint and immediately dispatches the next serialized automatic run while any upstream commits remain, including one- or two-commit tails. A large backlog is therefore drained continuously in successive bounded runs instead of pausing for the three-hour schedule between 50-commit releases. The schedule remains a fallback for later upstream pushes. A genuine merge, compile, test, signing or publication failure stops continuation; the next scheduled check can resume through the existing recovery path. Manual release is permitted earlier. No release occurs for a sync-only batch.

Manual modes: auto (normal thresholds), sync (integrate all available commits without publishing), release (integrate and publish now), validate (test without promoting or publishing). A push to fc/sync-request.txt triggers automatic mode. The workflow is serialized, uses only standard hosted runners, and retains candidate artifacts for three days. Main promotion is conditional on successful validation. Unknown conflicts block promotion; the public renderer fallback is retained rather than enabling private upstream code. A known compilation failure may be retried once against the next cumulative batch; unknown merge or verification conflicts stop immediately. A validated prefix is retained on later failure. APK signing takes place on a separate trusted runner; the signing secret is never passed to Gradle. Pending release tags preserve the exact signed candidate, and subsequent checks resume publication from its three-day retained signed artifact. The annotated pending tag stores the exact candidate and signed APK checksum. If the artifact expires after upload, recovery downloads and verifies the existing asset against the tag before publication. If nothing was uploaded and main is unchanged, an empty or incomplete draft can be cleared so the same version can be rebuilt. Unexpected assets or changed main block recovery. API reads retry transient failures. Policy pushes run validation without publishing.

## Upgrade contract

- Application ID com.spotify.music; permanent existing signing certificate; strictly increasing Android versionCode.
- APK brrMusic-v<version>.apk, one universal signed package. Obtainium: https://github.com/Batmancpu/brrMusic .
- Folder-only SAF access, existing preference and download URI keys, six approved launcher aliases and existing audio integration preserved.
- Main contains customized app and shared source, not raw Zenith source. For feature edits, change and test the materialized implementation; editing an archived overlay config does not reapply it.
- FC_SIGNING_KEY_PASSWORD is used only by the signing step. Never replace the existing encrypted signing-key.p12 or certificate record.
- A release requires actual previous APK identity verification, production unit tests, signed APK verification and artifact digest matching. Physical-device tests remain a separate requirement.
- The one-time branch archive records exact former tips in fc/branch-archive.tsv and archive/ tags before deletion. Experimental branch history is retained without merging retired experiments into production.
