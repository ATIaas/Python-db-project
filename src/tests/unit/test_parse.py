import pytest

from src.modules import parse as p

@pytest.mark.parametrize("line, expected", [
    ("key1:data1\n", ("key1", "data1")),
    ("key1:da:ta1\n", ("key1", "da:ta1")),
    ("key1:\n", ("key1", "")),
    ("?key1\n", ("key1", None)),
    ("\n", None),
    ("key1\n", None),
])
def test_parse(line, expected):
    """Parsing a line of the log returns its key and data, None as data for a delete and None for invalid lines"""

    assert p.parse(line) == expected, "parse should return the expected result"