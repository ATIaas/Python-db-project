from .log_line import delete_line

from .exceptions import DBKeyError

# Deletes the data stored under the key's position in memory
# And adds delete order to .txt
def delete(key: str, dataset: dict[str, str], path: str) -> None:
    if key in dataset:
        del dataset[key]

        with open(path, 'a') as file:
            file.write(delete_line(key))
    else:
        raise DBKeyError()