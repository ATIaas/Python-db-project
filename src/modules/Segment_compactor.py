import ctypes
import os
import tempfile
import threading

from io import TextIOWrapper , _WrappedBuffer
from typing import IO, cast
from collections.abc import Callable


from multiprocessing import  Condition, Process , Value
from multiprocessing.sharedctypes import Synchronized
from multiprocessing import synchronize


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

# specifically for the gen-xxx-seg-xxx style
class SegmentCompactor:

#locks and conditionals
    __condition_lock = Condition()

# thread
    __thread: Process

# flags
    __pending_action = Value('b', False)
    __end_task = Value('b', False)



    def __init__(self, data_path:str = ARCHIVE_PATH, index_path:str = INDEX_PATH)->None:
        self.__data_path: str = data_path
        self.__index_path: str = index_path
        self.__pending_action.value = True
        self.__end_task.value = False

        self.__thread = Worker(self.__condition_lock, self.__pending_action ,self.__end_task, self.__data_path, self.__index_path)



    def __del__(self)->None:
        self.__end_task.value = True
        self.__thread.join()


# public method
    def notify_changes(self)->None:
        self.__pending_action.value = True
        if self.__condition_lock.acquire(block=False):
            self.__condition_lock.notify()
            self.__condition_lock.release()









class Worker(Process):
#constants
    MIN_LINES_PER_INDEX:int = 10
    MAX_INDEXES:int = 3
    INDEX_GAIN_PER_GEN:int = 1

#locks and conditionals
    #__condition_lock : Condition



# flags
    __pending_action: Synchronized[bool]
    __end_task: Synchronized[bool]

#lambdas
    __file_list_parser: Callable[[str],list[str]] = lambda x: [x, x.split("-", 2)[1], x.rsplit("-", 1)[1]]

    def __init__(self, conditional: synchronize.Condition, pending_act: Synchronized[bool], end_task: Synchronized[bool],
                 data_path:str = ARCHIVE_PATH, index_path:str = INDEX_PATH)->None:
        super().__init__()
        self.__data_path: str = data_path
        self.__index_path: str = index_path
        self.__condition_lock = conditional
        self.__pending_action = pending_act
        self.__end_task = end_task

        self.__work()

#thread main function
    def __work(self)->None:
        self.__condition_lock.acquire()
        while not self.__end_task:
            self.__condition_lock.wait_for(lambda: self.__pending_action.value or self.__end_task.value)
            if self.__end_task:
                continue # skips to end of loop
            self.__check_files()
            self.__pending_action.value = False
        self.__condition_lock.release()


#thread subfunctions
    def __check_files(self) -> None:
        changes_done :bool = True
        while changes_done: # I don't like this while but not sure how to make it without *ptr
            changes_done = False

            files = os.listdir(self.__data_path)
            segments = list[list[str]]([self.__file_list_parser(file) for file in files])
            segments = sorted(segments, key=lambda x: x[1], reverse=False) #sorting by generation

            current:list[str]|None = None
            for segment in segments:
                if current is None:
                    current = segment
                    continue
                elif int(segment[1]) == int(current[1]):
                    current = self.__merge_segment(current, segment)
                    review = current
                    changes_done = True
                else:
                    current = segment


    def __merge_segment(self, segment_1:list[str], segment_2:list[str])->list[str]|None:
        next_gen = int(segment_1[1]) + 1
        segment_number = max(int(segment_1[2]), int(segment_2[2]))
        reverse: bool = segment_number == int(segment_1[2]) # segment 2 earlier than 1
        which_file: int = 1

        try:
            file_1 = open(os.path.join(self.__data_path, segment_1[0]), 'r')
            which_file += 1
            file_2 = open(os.path.join(self.__data_path, segment_2[0]), 'r')
        except FileNotFoundError:
            if which_file == 1:
                return segment_2
            return None
        f_desc, tmp = tempfile.mkstemp(dir = SPATH + "/tmp", prefix= ".merge" ,suffix = ".tmp")

        index : dict[str,int] = {}
        with os.fdopen(f_desc, "w") as f:
            index = self.__write_temp_file(f, file_1, file_2, reverse)
        file_1.close() ; file_2.close()
        try:                                # keep the original file's permissions
            os.chmod(tmp, os.stat(os.path.join(self.__data_path, segment_1[0])).st_mode & 0o7777)
        except FileNotFoundError:
            return None

        f_index_desc, index_tmp = tempfile.mkstemp(dir=SPATH + "/tmp", prefix=".index", suffix=".tmp")
        with os.fdopen(f_index_desc, "w") as f:
            self.__write_temp_index(f, index, next_gen)

        new_file_name = self.generate_new_segment_name(next_gen, segment_number)

        self.__finalize__files(tmp, segment_1[0], segment_2[0], index_tmp, next_gen, new_file_name)

        ret: list[str] = [new_file_name, new_file_name.split("-",2)[1], new_file_name.rsplit("-", 1)[1]]
        return ret


# AUX functions
    def __write_temp_file(self, tmp_f: TextIOWrapper[_WrappedBuffer],
                          f1 : TextIOWrapper[_WrappedBuffer]|IO[str], f2 : TextIOWrapper[_WrappedBuffer]|IO[str],
                          reverse:bool) -> dict[str, int]:
        """
        :param tmp_f: TextIOWrapper[_WrappedBuffer] (aka opened file)
        :param f1: TextIOWrapper[_WrappedBuffer] (aka opened file)
        :param f2: TextIOWrapper[_WrappedBuffer] (aka opened file)
        :param reverse: whether f1 came after f2
        :return: the index candidate with {key:position} with seek()
        """
        file_1_empty: bool = False ; file_2_empty: bool = False
        tuple_f1: tuple[str, str | None] | None = None
        tuple_f2: tuple[str, str | None] | None = None
        line_f1: str; line_f2: str

        index: dict[str, int] = {}
        counter: int = 0 ; writen_key: str|None = None

        while not (file_1_empty and file_2_empty):
            if tuple_f1 == None and not file_1_empty:
                line_f1 = f1.readline()
                if not line_f1:
                    file_1_empty = True
                else:
                    tuple_f1 = parse(line_f1)
            if tuple_f2 == None and not file_2_empty:
                line_f2 = f2.readline()
                if not line_f2:
                    file_2_empty = True
                else:
                    tuple_f2 = parse(line_f2)
            if (tuple_f1 == None and not file_1_empty) or (tuple_f2 == None and not file_2_empty):
                continue

            #one file is empty
            if file_1_empty:
                tmp_f.write(line_f2 + "\n")
                tuple_f2 = cast(tuple[str, str | None], tuple_f2)
                writen_key = tuple_f2[0]
                tuple_f2 = None
                continue
            elif file_2_empty:
                tmp_f.write(line_f1 + "\n")
                tuple_f1 = cast(tuple[str, str | None], tuple_f1)
                writen_key = tuple_f1[0]
                tuple_f1 = None
                continue

            tuple_f1 = cast(tuple[str, str | None], tuple_f1)
            tuple_f2 = cast(tuple[str, str | None], tuple_f2)

            # different keys
            if tuple_f1[0] < tuple_f2[0]:
                tmp_f.write(line_f1 + "\n")
                writen_key = tuple_f1[0]
                tuple_f1 = None
            elif tuple_f1[0] > tuple_f2[0]:
                tmp_f.write(line_f2 + "\n")
                writen_key = tuple_f2[0]
                tuple_f2 = None

            #same key
            elif tuple_f1[0] == tuple_f2[0]:
                if tuple_f1[1] == tuple_f2[1]:
                    tmp_f.write(line_f1 + "\n")
                    writen_key = tuple_f1[0]
                elif reverse:
                    if tuple_f1[1] is not None:
                        tmp_f.write(line_f1 + "\n")
                        writen_key = tuple_f1[0]
                else:
                    if tuple_f2 is not None:
                        tmp_f.write(line_f2 + "\n")
                        writen_key = tuple_f2[0]
                tuple_f1 = None
                tuple_f2 = None

            if writen_key is not None:
                counter += 1
                if counter >= self.MIN_LINES_PER_INDEX :
                    counter = 0
                    index[writen_key] = tmp_f.tell()

        return index # returns the index candidate


    def __trim_index(self, index: dict[str, int], generation: int ) -> dict[str, int]:
        max_index = self.MAX_INDEXES + self.INDEX_GAIN_PER_GEN * generation

        if len(index) <= max_index:
            return index

        step: float|int = len(index) / max_index
        new_index: dict[str, int] = {}
        current_pos: int = 0
        ordered_keys: list[str] = sorted(index.keys())

        while current_pos < len(index):
            candidate_key: str = ordered_keys[current_pos]
            new_index[candidate_key] = index[candidate_key]
            current_pos = int(current_pos + step)

        return new_index


    def __write_temp_index(self, tmp_f : TextIOWrapper[_WrappedBuffer] , index: dict[str, int], generation:int) -> None:
        index = self.__trim_index(index, generation)
        for key in sorted(index.keys()):
            tmp_f.write(f"{key}:{index[key]}\n")

    @staticmethod
    def generate_new_segment_name(generation: int, segment: int) -> str:
        ret = "gen"
        sep = "-"

        gen_str: str = str(generation)
        while len(gen_str) < MAX_ENUMERATE_LEN:
            gen_str = "0" + gen_str

        ret += sep + gen_str
        ret += sep + "seg"

        seg:str = str(segment)
        while len(seg) < MAX_ENUMERATE_LEN:
            seg = "0" + seg

        ret += sep + seg
        return ret


    @staticmethod
    def __finalize__files(temp_data: str, segment_1: str, segment_2: str,
                          temp_index: str, generation: int, new_file_name:str) -> None:

        def unlink_file(file_path: str) -> None:
            try:
                os.unlink(file_path)  # don't leave a stray temp file behind
            except FileNotFoundError:
                pass

        archive_path = os.path.join(ARCHIVE_PATH, new_file_name)
        index_path = os.path.join(INDEX_PATH, new_file_name)
        open(archive_path, "w").close()
        open(index_path, "w").close()
        os.replace(temp_data, archive_path)
        os.replace(temp_index, index_path)

        unlink_file(temp_data)
        unlink_file(temp_index)
        unlink_file(os.path.join(ARCHIVE_PATH, segment_1))
        unlink_file(os.path.join(ARCHIVE_PATH, segment_2))
        if generation > 1:
            unlink_file(os.path.join(INDEX_PATH, segment_1))
            unlink_file(os.path.join(INDEX_PATH, segment_2))










