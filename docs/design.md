# How media-sorter works

## Rules
- Watch the downloads folder, including subfolders. Ignore anything that isn't video or subtitles.
- A file is ready once its size and time have been unchanged for a while, nothing has it open for writing, and no partial-download file sits beside it.
- Movies go to `Title (Year)/`; episodes to `Show/Season N/`. Existing folders are reused, whatever their spelling. File names are kept.
- Matching subtitles travel with their video.
- On the same disk, rename. Between disks, copy, read the copy back, compare checksums, then delete the original. Never overwrite.
- Do nothing while the library drive isn't mounted.
- Leave in Downloads and flag once: no year or episode tag, too small to be a movie, already in library, disk nearly full.
- Every move is logged and can be undone. An undone file is left alone until renamed.

**Out of scope:** downloading, renaming to official titles, replacing with better quality, transcoding.

## Pieces
| File | Job |
|---|---|
| `names.py` | file name -> `Movie`, `Episode` or `Unclear`, using guessit |
| `library.py` | where it goes, and whether it's already there |
| `transfer.py` | safe move |
| `sorter.py` | scan, readiness, flags, history, undo |
| `config.py` | settings file |
| `setup.py` | guided setup and the systemd user service |
| `cli.py` | commands and notifications |

Settings are in `~/.config/media-sorter/`, history in `~/.local/state/media-sorter/`.
