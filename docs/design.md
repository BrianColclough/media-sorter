# media-sorter: design and plan

**Status:** approved in chat, 2026-12-29.

**Why:** movies and episodes saved to `~/Downloads` were being filed into the Jellyfin library by hand.

## Behaviour
- Watch `~/Downloads` (including subfolders). Ignore anything that isn't video or subtitles.
- A file is ready once its size and time have been unchanged for 30 s, nothing has it open for writing, and no partial-download file sits beside it.
- Movies go to `Movies/Title (Year)/`; episodes to `TV Shows/Show/Season N/`. Existing folders are reused, whatever their spelling (`season2`). File names are kept.
- Matching subtitles travel with their video.
- Copy, read the copy back and compare checksums, then delete the original. Never overwrite.
- Do nothing while `/mnt/storage` isn't mounted.
- Leave in Downloads and flag once: no year or episode tag, movies under 300 MB, already in library, disk nearly full.
- Every move is logged and can be undone. An undone file is left alone until renamed.

**Not doing:** downloading, renaming to official titles, replacing with better quality, transcoding.

## Approaches
- Sonarr/Radarr: free, but built to manage downloading too.
- FileBot: good renamer, paid, still needs automation around it.
- **Small Python service using guessit: chosen.** Fits the existing folders.

## Pieces
| File | Job |
|---|---|
| `media_sorter/names.py` | file name -> `Movie`, `Episode` or `Unclear` |
| `media_sorter/library.py` | where it goes, and whether it's already there |
| `media_sorter/transfer.py` | verified copy-then-delete |
| `media_sorter/sorter.py` | scan, readiness, flags, history, undo |
| `media_sorter/cli.py` | `watch`, `check`, `status`, `undo`, notifications |

Only system Python is used; guessit is installed into `vendor/`, so Conda changes don't affect it.

## Failure cases with their own tests
1. A stalled download must not be moved half-finished.
2. Drive unplugged: nothing written to the empty mount folder.
3. Copy corrupted or interrupted: original kept, no partial left.
4. Sequels ("Part II") must not land in the first film's folder.
5. Undo must not be re-sorted straight away.
