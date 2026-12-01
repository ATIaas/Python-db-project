from .parse import parse

def start_dataset(path: str) -> dict[str, str]:
    """Reads the log and returns the latest value of each live key. Creates the log if it does not exist."""
    dataset: dict[str, str] = {}
    try:
        with open(path, "r") as f:
            lines: list[str] = f.readlines() # this can get out of hand with a large enough dataset
    except FileNotFoundError:
        with open(path, "w"):
            pass
        return dataset
    for line in lines:
        parsed = parse(line)
        if parsed is None:
            continue
        key, data = parsed
        if data is None:
            dataset.pop(key, None)
        else:
            dataset[key] = data
    return dataset