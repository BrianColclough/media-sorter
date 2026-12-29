# media-sorter

Watches `~/Downloads` and files finished movies and episodes into `/mnt/storage/Movies` and `/mnt/storage/TV Shows`.

Every copy is checked against the original before the original is deleted, and nothing in the library is ever overwritten.

## Install

Needs Linux with systemd and Python 3.10 or newer. The service expects the project at `~/Projects/media-sorter`.

```bash
git clone https://github.com/BrianColclough/media-sorter.git ~/Projects/media-sorter
cd ~/Projects/media-sorter
python3 -m pip install --target vendor -r requirements.txt
ln -s ~/Projects/media-sorter/media-sorter ~/.local/bin/media-sorter
mkdir -p ~/.config/systemd/user
ln -s ~/Projects/media-sorter/media-sorter.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now media-sorter
```

Set your own folders in `Config` in `media_sorter/sorter.py` before starting it.

## Use

| Command | What it does |
|---|---|
| `media-sorter` | recent moves, and videos left in Downloads with the reason |
| `media-sorter check` | preview what would happen, without moving anything |
| `media-sorter undo` | put the latest move back in Downloads (repeat to go further back) |
| `systemctl --user stop media-sorter` | pause until next login (`disable --now` to turn off for good) |
| `journalctl --user -u media-sorter` | full log |

- A video left behind for its name gets sorted once you rename it to `Title 2024.mkv` or `Show S01E02.mkv`.
- Undone files are left alone until renamed.
- Subtitles only move together with their video.
- After editing `Config`, run `systemctl --user restart media-sorter`.
- Tests: `/usr/bin/python3 -m unittest`
- Design: `docs/design.md`
