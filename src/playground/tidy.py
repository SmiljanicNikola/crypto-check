"""Sort the loose files in a folder (Downloads by default) into subfolders.

python -m playground.tidy            preview, changes nothing
python -m playground.tidy --apply    move the files
python -m playground.tidy --undo     put the last batch back
"""

import argparse
import json
from collections import Counter
from collections.abc import Collection
from pathlib import Path

# Edit this to change where things go. Anything not listed ends up in "Other".
CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".heic", ".avif", ".tiff"},
    "PDFs": {".pdf"},
    "Documents": {".doc", ".docx", ".txt", ".md", ".rtf", ".pages", ".ppt", ".pptx", ".key"},
    "Spreadsheets": {".xls", ".xlsx", ".csv", ".numbers"},
    "Videos": {".mp4", ".mov", ".mkv", ".avi", ".webm"},
    "Audio": {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Installers": {".dmg", ".pkg", ".iso"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".sql", ".sh"},
}
UNFINISHED = {".crdownload", ".download", ".part", ".tmp"}
LOG_NAME = ".tidy-log.json"

Move = tuple[Path, Path]


def category_for(file: Path) -> str:
    for category, extensions in CATEGORIES.items():
        if file.suffix.lower() in extensions:
            return category
    return "Other"


def free_path(wanted: Path, taken: Collection[Path] = ()) -> Path:
    """Return `wanted`, or "name (1).ext" and so on if that name is in use."""
    candidate, number = wanted, 1
    while candidate.exists() or candidate in taken:
        candidate = wanted.with_name(f"{wanted.stem} ({number}){wanted.suffix}")
        number += 1
    return candidate


def plan_moves(folder: Path) -> list[Move]:
    """Decide where each loose file goes. Folders and hidden files are left alone."""
    moves: list[Move] = []
    taken: set[Path] = set()
    for file in sorted(folder.iterdir()):
        if file.name.startswith(".") or file.is_symlink() or not file.is_file():
            continue
        if file.suffix.lower() in UNFINISHED:
            continue
        target = free_path(folder / category_for(file) / file.name, taken)
        taken.add(target)
        moves.append((file, target))
    return moves


def read_log(folder: Path) -> list[list[list[str]]]:
    log = folder / LOG_NAME
    return json.loads(log.read_text(encoding="utf-8")) if log.exists() else []


def write_log(folder: Path, batches: list[list[list[str]]]) -> None:
    (folder / LOG_NAME).write_text(json.dumps(batches, indent=2), encoding="utf-8")


def apply_moves(folder: Path, moves: list[Move]) -> None:
    # Logged before moving, so an interrupted run can still be undone.
    batch = [[str(old.relative_to(folder)), str(new.relative_to(folder))] for old, new in moves]
    write_log(folder, [*read_log(folder), batch])
    for old, new in moves:
        new.parent.mkdir(exist_ok=True)
        old.rename(new)


def undo_last(folder: Path) -> int:
    """Put the last batch back and return how many files were restored."""
    batches = read_log(folder)
    if not batches:
        return 0
    restored = 0
    for old, new in batches[-1]:
        moved = folder / new
        if moved.exists():  # skip files you have since moved or deleted
            moved.rename(free_path(folder / old))
            restored += 1
    write_log(folder, batches[:-1])
    return restored


def main() -> None:
    parser = argparse.ArgumentParser(description="Sort loose files into subfolders.")
    parser.add_argument("folder", nargs="?", type=Path, default=Path.home() / "Downloads")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true", help="move the files")
    action.add_argument("--undo", action="store_true", help="put the last batch back")
    args = parser.parse_args()

    folder = args.folder.expanduser().resolve()
    if not folder.is_dir():
        parser.error(f"not a folder: {folder}")

    if args.undo:
        print(f"Put back {undo_last(folder)} files in {folder}")
        return

    moves = plan_moves(folder)
    if not moves:
        print(f"{folder} is already tidy")
        return

    for old, new in moves:
        print(f"{old.name}  ->  {new.relative_to(folder)}")
    print()
    for category, count in Counter(new.parent.name for _, new in moves).most_common():
        print(f"{category:<14}{count:>5}")

    if args.apply:
        apply_moves(folder, moves)
        print(f"\nMoved {len(moves)} files. Run again with --undo to put them back.")
    else:
        print(f"\nPreview only: {len(moves)} files would move. Run again with --apply to do it.")


if __name__ == "__main__":
    main()
