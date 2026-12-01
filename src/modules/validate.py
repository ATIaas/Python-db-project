from .exceptions import DBValueError, DBKeyError

def validate_key(key: str) -> None:
    """Raises DBKeyError if the key would corrupt the log."""
    match key:
        case "":
            raise DBKeyError("key cannot be empty")
        case _ if ":" in key:
            raise DBKeyError("key cannot contain \":\"")
        case _ if key.startswith("?"):
            raise DBKeyError("key cannot start with \"?\"")
        case _ if "\n" in key:
            raise DBKeyError("key cannot contain line breaks")
        case _:
            return

def validate_data(data: str) -> None:
    """Raises DBValueError if the data would corrupt the log."""
    match data:
        case _ if "\n" in data:
            raise DBValueError("data cannot contain line breaks")
        case _:
            return
