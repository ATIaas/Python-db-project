def parse(line: str, dataset: dict[str, str]) -> None:
    """Applies one line of the log to dataset: key:data saves the data, ?key deletes the key."""
    line = line.rstrip("\n")
    if line.startswith("?"):
        key = line[1:]
        if key in dataset:
            del dataset[key]
    elif ":" in line:
        key, data = line.split(":", 1)
        dataset[key] = data