from src.modules import consolidate
from src.modules import initialize
from src.modules import get
from src.modules import set
from src.modules import delete
import os
import re
import shutil
from src.modules import memtable
from src.modules.log_line import set_line, delete_line
from src.modules.parse import parse
from src.modules.exceptions import DBKeyError
from src.modules.Segment_compactor import SegmentCompactor


class Database:
    def __init__(self, path="./data"):
        folder = path + "_segments"
        if not os.path.exists(path):
            shutil.rmtree(folder, ignore_errors=True)  # new database: drop old segments
        self.dataset = initialize.start_dataset(path)
        self.path = path
        self.active_path = os.path.join(folder, "active")  # backup of the memtable
        self.segments_path = os.path.join(folder, "Archive", "Data")
        self.index_path = os.path.join(folder, "Archive", "Index")
        os.makedirs(self.segments_path, exist_ok=True)
        self.compactor = None  # started when the first segment is full
        self.memtable = {}
        self.commands = 0  # set and delete commands in the current segment
        if os.path.exists(self.active_path):
            with open(self.active_path) as f:
                for line in f:
                    parsed = parse(line)
                    if parsed is not None:
                        self.memtable[parsed[0]] = parsed[1]
                        self.commands += 1

    def _record(self, key, value):
        """Keeps the change in the memtable (None means deleted) and archives it when full."""
        with open(self.active_path, "a") as f:
            f.write(delete_line(key) if value is None else set_line(key, value))
        self.memtable[key] = value
        self.commands += 1
        if self.commands < memtable.MAX_SIZE:
            return
        if self.compactor is None:
            self.compactor = SegmentCompactor(self.segments_path, self.index_path)
        numbers = [int(name.rsplit("-", 1)[1]) for name in os.listdir(self.segments_path)
                   if re.fullmatch(r"gen-\d+-seg-\d+", name)]
        segment = os.path.join(self.segments_path, f"gen-000-seg-{max(numbers, default=0) + 1:03d}")
        memtable.dump(self.memtable, segment + ".part")
        os.replace(segment + ".part", segment)  # the compactor never sees half a file
        os.remove(self.active_path)
        self.commands = 0
        self.compactor.notify_changes()

    def _lookup(self, key):
        """Searches the memtable, then the segments from newest to oldest.
        Returns (found, value); value None means the key was deleted."""
        if key in self.memtable:
            return True, self.memtable[key]
        while True:
            found = [(int(m[1]), -int(m[2]), m[0]) for name in os.listdir(self.segments_path)
                     if (m := re.fullmatch(r"gen-(\d+)-seg-(\d+)", name))]
            try:
                for _, _, name in sorted(found):
                    with open(os.path.join(self.segments_path, name)) as f:
                        for line in f:
                            parsed = parse(line)
                            if parsed is not None and parsed[0] == key:
                                return True, parsed[1]
                return False, None
            except FileNotFoundError:
                continue  # merged while we were reading: list the folder again

    def set(self, key, value):
        try:
            set.set(key, value, self.dataset, self.path)
            self._record(key, value)
            return {"ok": True, "Result": "Set key " + key + " to " + value}
        except:
            return {"ok": False, "Result": "Integrate this with the exceptions later"}

    def get(self, key):
        try:
            found, value = self._lookup(key)
            if found and value is None:
                raise DBKeyError()
            if found:
                return {"ok": True, "Result": value}
            res = get.get(key, self.dataset)
            return {"ok": True, "Result": res}
        except:
            return {"ok": False, "Result": "Integrate this with the exceptions later"}

    def delete(self, key):
        try:
            delete.delete(key, self.dataset, self.path)
            self._record(key, None)
            return {"ok": True, "Result": "Deleted key " + key}
        except:
            return {"ok": False, "Result": "Integrate this with the exceptions later"}

    def consolidate(self):
        try:
            consolidate.consolidate(self.path, self.dataset)
            return {"ok": True, "Result": "Consolidated"}
        except Exception as e:
            return {"ok": False, "Result": f"{type(e).__name__}: {e}"}


defpath = "./data"
db = Database(defpath)
print(db.set("donkey", "kong"))
print(db.get("donkey"))
print(db.delete("donkey"))
print(db.consolidate())