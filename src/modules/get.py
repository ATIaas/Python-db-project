from .exceptions import DBKeyError

def get(key: str, dataset: dict[str, str]) -> str:
    """Returns the data stored under the key. Raises DBKeyError if it doesn't exist."""
    try:
        return dataset[key]
    except:
        raise DBKeyError()

