import os
import re
import tempfile
from multiprocessing import Event, Process
from multiprocessing.synchronize import Event as EventType
from multiprocessing.util import Finalize

from .parse import parse

# In archive naming convention
# gen-000 just entered
# gen-001-seg-{last segment num}
# Index will contain the indexes of the files and will have the same name

# constants
SPATH = "src/db_segments"
ARCHIVE_PATH = SPATH + "/Archive/Data"
INDEX_PATH = SPATH + "/Archive/Index"

MAX_ENUMERATE_LEN = 3
SEGMENT_NAME = re.compile(r"gen-(\d+)-seg-(\d+)")


# specifically for the gen-xxx-seg-xxx style
class SegmentCompactor:
    """Starts the background worker and tells it when there are new segments."""

    def __init__(self, data_path: str = ARCHIVE_PATH, index_path: str = INDEX_PATH) -> None:
        os.makedirs(data_path, exist_ok=True)
        os.makedirs(index_path, exist_ok=True)

        pending = Event()
        end = Event()
        pending.set()  # compact whatever was left from a previous run

        worker = Worker(pending, end, data_path, index_path)
        worker.start()
        # runs on close(), on garbage collection or at program exit
        self.__finalizer = Finalize(self, SegmentCompactor._stop,
                                    args=(worker, pending, end), exitpriority=10)
        self.__pending = pending

    def notify_changes(self) -> None:
        self.__pending.set()

    def close(self) -> None:
        """Finishes the pending merges and stops the worker."""
        self.__finalizer()

    @staticmethod
    def _stop(worker: Process, pending: EventType, end: EventType) -> None:
        end.set()
        pending.set()  # wake the worker up
        worker.join()


class Worker(Process):
    MIN_LINES_PER_INDEX: int = 10
    MAX_INDEXES: int = 3
    INDEX_GAIN_PER_GEN: int = 1

    def __init__(self, pending: EventType, end: EventType,
                 data_path: str = ARCHIVE_PATH, index_path: str = INDEX_PATH) -> None:
        super().__init__()  # a process, not a thread: the GIL stops threads running in parallel
        self.__pending = pending
        self.__end = end
        self.__data_path = data_path
        self.__index_path = index_path
        # inside Archive, so segment.py never lists it as a segment
        self.__tmp_path = os.path.join(os.path.dirname(data_path), "tmp")

    # process main function
    def run(self) -> None:
        while True:
            self.__pending.wait()
            self.__pending.clear()  # cleared before working, so no notification is lost
            self.__check_files()
            if self.__end.is_set() and not self.__pending.is_set():
                break

    # merges pairs of the same generation until there are none left
    def __check_files(self) -> None:
        while True:
            segments = []
            for name in os.listdir(self.__data_path):
                match = SEGMENT_NAME.fullmatch(name)
                if match:
                    segments.append((int(match[1]), int(match[2]), name))
            segments.sort()  # by generation, then oldest first

            for older, newer in zip(segments, segments[1:]):
                if older[0] == newer[0]:
                    self.__merge_segments(older, newer)
                    break
            else:
                return

    def __merge_segments(self, older: tuple[int, int, str], newer: tuple[int, int, str]) -> None:
        generation = older[0] + 1
        old_names = (older[2], newer[2])

        # key -> line. Later lines win, so the files don't need to be sorted.
        # Tombstones are kept: an older generation may still hold the key.
        lines: dict[str, str] = {}
        for name in old_names:
            with open(os.path.join(self.__data_path, name), "r") as f:
                for line in f:
                    parsed = parse(line)
                    if parsed is not None:
                        lines[parsed[0]] = line.rstrip("\n") + "\n"

        os.makedirs(self.__tmp_path, exist_ok=True)
        data_desc, data_tmp = tempfile.mkstemp(dir=self.__tmp_path, prefix=".merge", suffix=".tmp")
        index: dict[str, int] = {}
        with os.fdopen(data_desc, "w", newline="\n") as f:
            for counter, key in enumerate(sorted(lines), start=1):
                if counter % self.MIN_LINES_PER_INDEX == 0:
                    index[key] = f.tell()  # position where the line of this key starts
                f.write(lines[key])

        index_desc, index_tmp = tempfile.mkstemp(dir=self.__tmp_path, prefix=".index", suffix=".tmp")
        with os.fdopen(index_desc, "w", newline="\n") as f:
            for key, position in self.__trim_index(index, generation).items():
                f.write(f"{key}:{position}\n")

        # keep the original file's permissions
        mode = os.stat(os.path.join(self.__data_path, older[2])).st_mode & 0o7777
        os.chmod(data_tmp, mode)

        new_name = self.generate_new_segment_name(generation, newer[1])
        os.replace(data_tmp, os.path.join(self.__data_path, new_name))
        os.replace(index_tmp, os.path.join(self.__index_path, new_name))

        for name in old_names:
            for folder in (self.__data_path, self.__index_path):
                try:
                    os.unlink(os.path.join(folder, name))
                except FileNotFoundError:
                    pass  # gen-000 segments have no index

    def __trim_index(self, index: dict[str, int], generation: int) -> dict[str, int]:
        max_index = self.MAX_INDEXES + self.INDEX_GAIN_PER_GEN * generation
        if len(index) <= max_index:
            return index
        keys = list(index)  # already in alphabetical order
        step = len(keys) / max_index
        return {keys[int(i * step)]: index[keys[int(i * step)]] for i in range(max_index)}

    @staticmethod
    def generate_new_segment_name(generation: int, segment: int) -> str:
        return f"gen-{generation:0{MAX_ENUMERATE_LEN}d}-seg-{segment:0{MAX_ENUMERATE_LEN}d}"