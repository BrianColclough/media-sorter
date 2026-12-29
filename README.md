# media-sorter

Watches your downloads folder and files finished movies and TV episodes into your Jellyfin, Plex or Emby library.

```
Downloads/Some.Movie.2024.1080p.WEB-DL.mkv  ->  Movies/Some Movie (2024)/
Downloads/Some.Show.S01E02.1080p.mkv        ->  TV Shows/Some Show/Season 1/
```

- **Fits the library you have.** Existing show and season folders are reused, even ones named like `season2`. File names are kept.
- **Careful with your files.** It waits for downloads to finish, never overwrites anything, and checks every copy between drives before deleting the original.
- **Doesn't guess.** Anything unclear, or already in your library, stays in Downloads, and a notification tells you why.
- **Undo.** `media-sorter undo` puts the latest move back.

## Install

You need Linux, Python 3.11 or newer, and [pipx](https://pipx.pypa.io/stable/installation/).

```bash
pipx install git+https://github.com/BrianColclough/media-sorter.git
media-sorter setup
```

Setup asks where your downloads, movies and TV shows live, previews what it would do with videos already in Downloads, then offers to start sorting in the background. Run it again any time to change folders.

To skip the questions:

```bash
media-sorter setup --downloads ~/Downloads --movies /path/to/Movies --tv /path/to/TV --yes
```

## Commands

| Command | What it does |
|---|---|
| `media-sorter` | recent moves, and videos left in Downloads with the reason |
| `media-sorter check` | preview what would happen, without moving anything |
| `media-sorter undo` | put the latest move back in Downloads (repeat to go further back) |
| `media-sorter setup` | change folders |
| `media-sorter watch` | run in the foreground, for systems without systemd |

## Settings

These live in `~/.config/media-sorter/config.toml`. After editing, run `systemctl --user restart media-sorter`.

| Setting | Meaning | Default |
|---|---|---|
| `downloads`, `movies`, `tv` | your folders | chosen in setup |
| `require_mounted` | do nothing unless these drives are mounted | found by setup |
| `settle_seconds` | how long a download must be unchanged | 30 |
| `min_movie_size_mb` | smaller videos aren't treated as movies | 300 |

## Good to know

- **A video was left behind because of its name:** rename it to something like `Title 2024.mkv` or `Show S01E02.mkv`.
- **Undone files** are left alone until you rename them.
- **Subtitles** move together with their video, not on their own.
- **Better-quality copies** of something you already have stay in Downloads.
- **Large personal videos** with a year in the name, like `Wedding 2026.mp4`, look like movies. Undo fixes that.
- **Your media server** needs to be able to read files you create, and to have library monitoring on to notice new ones by itself.
- **On a server you don't stay logged in to,** run `loginctl enable-linger` so sorting continues after you log out.
- **Log:** `journalctl --user -u media-sorter`

## Pause, update or remove

```bash
systemctl --user stop media-sorter           # pause until next login
pipx upgrade media-sorter && systemctl --user restart media-sorter

systemctl --user disable --now media-sorter  # remove
rm ~/.config/systemd/user/media-sorter.service
pipx uninstall media-sorter
```

## Development

```bash
git clone https://github.com/BrianColclough/media-sorter.git && cd media-sorter
python3 -m pip install --target vendor "guessit>=4.5,<5"
python3 -m unittest
./media-sorter --help
```

How it works: [docs/design.md](docs/design.md)
