import pytest

from src.modules import memtable as m

@pytest.mark.parametrize("memtable, expected", [
    ({"key2": "data2", "key3": "data3", "key1": "data1"}, ["key1:data1\n", "key2:data2\n", "key3:data3\n"]),
    ({"key2": "data2", "key1": None}, ["?key1\n", "key2:data2\n"]),
    ({"b": "data1", "a": "", "c": None}, ["a:\n", "b:data1\n", "?c\n"]),
    ({}, []),
])
def test_dump(path, memtable, expected):
    """Dumping the memtable writes the keys in alphabetical order, deleted keys as a delete line"""

    m.dump(memtable, path)

    with open(path, "r") as f:
        text = f.readlines()

    assert text == expected, "The segment should have the keys in alphabetical order"

@pytest.mark.parametrize("size, expected", [
    (0, False),
    (m.MAX_SIZE - 1, False),
    (m.MAX_SIZE, True),
])
def test_is_full(size, expected):
    """The memtable is full when it reaches MAX_SIZE keys"""

    memtable: dict[str, str | None] = {f"key{i}": "data" for i in range(size)}

    assert m.is_full(memtable) == expected, "is_full should be True only at MAX_SIZE keys"

def test_dump_clears(path):
    """Dumping the memtable leaves it empty"""

    memtable: dict[str, str | None] = {"key1": "data1", "key2": None}

    m.dump(memtable, path)

    assert memtable == {}, "The memtable should be empty after the dump"