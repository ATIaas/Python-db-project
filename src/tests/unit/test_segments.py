import os

from src.modules.Segment_compactor import SegmentCompactor


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def compact(tmp_path, segments):
    data, index = tmp_path / "Data", tmp_path / "Index"
    data.mkdir()
    for name, text in segments.items():
        write(data / name, text)
    SegmentCompactor(str(data), str(index)).close()
    return {name: (data / name).read_text() for name in os.listdir(data)}


def test_merge_keeps_newest_value(tmp_path):
    result = compact(tmp_path, {"gen-000-seg-001": "a:old\nb:1\n",
                                "gen-000-seg-002": "a:new\n"})
    assert result == {"gen-001-seg-002": "a:new\nb:1\n"}


def test_tombstone_is_not_lost_after_merging(tmp_path):
    # regression: dropping the tombstone would bring back a:old from gen-001
    result = compact(tmp_path, {"gen-001-seg-002": "a:old\n",
                                "gen-000-seg-003": "?a\n",
                                "gen-000-seg-004": "b:1\n"})
    assert result == {"gen-002-seg-004": "?a\nb:1\n"}


def open_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # DBmain has demo code that writes ./data on import
    from src.DBmain import Database
    return Database, str(tmp_path / "db")


def test_segment_is_archived_after_20_commands(tmp_path, monkeypatch):
    Database, path = open_database(tmp_path, monkeypatch)
    db = Database(path)
    for i in range(19):
        assert db.set("key", str(i))["ok"]
    assert db.compactor is None
    assert db.delete("key")["ok"]
    db.compactor.close()

    with open(path + "_segments/Archive/Data/gen-000-seg-001") as f:
        assert f.read() == "?key\n"
    assert not Database(path).get("key")["ok"]


def test_restart_keeps_changes_not_yet_archived(tmp_path, monkeypatch):
    Database, path = open_database(tmp_path, monkeypatch)
    db = Database(path)
    for i in range(20):
        db.set(f"k{i}", "old")
    db.compactor.close()
    db.set("k1", "new")
    db.delete("k2")

    db = Database(path)
    assert db.get("k1")["Result"] == "new"
    assert not db.get("k2")["ok"]
    assert db.get("k3")["Result"] == "old"