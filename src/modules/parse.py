def parse(line: str) -> tuple[str, str | None] | None:
    """Parses one line of the log: key:data returns (key, data), ?key returns (key, None), invalid lines return None."""
    line = line.rstrip("\n")
    if line.startswith("?"):
        return line[1:], None
    if ":" in line:
        key, data = line.split(":", 1)
        return key, data
    return None