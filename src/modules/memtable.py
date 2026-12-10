from .log_line import set_line, delete_line


MAX_SIZE: int = 20


def is_full(memtable: dict[str, str | None]) -> bool:
    """Returns True if the memtable has reached MAX_SIZE keys."""
    return len(memtable) >= MAX_SIZE


def dump(memtable: dict[str, str | None], path: str) -> None:
    """Writes the memtable to a segment file with the keys in alphabetical order and empties it. A key with None data is written as a delete."""
    with open(path, "w") as f:
        for key in sorted(memtable.keys()):
            data = memtable[key]
            if data is None:
                f.write(delete_line(key))
            else:
                f.write(set_line(key, data))
    memtable.clear()
