import os
import tempfile

from .Segment_compactor import SegmentCompactor

SPATH = "src/db_segments"

# In archive naming convention
# gen-000 just entered
# gen-001-seg-{last segment num}
# Index will contain the indexes of the files and will have the same name

ARCHIVE_PATH = SPATH + "/Archive/Data"
INDEX_PATH = SPATH + "/Archive/Index"



def archive_segment(filename :str, compactor: SegmentCompactor) -> None:
    new_filename = "gen-000-" + filename
    os.replace(SPATH + "/" + filename, ARCHIVE_PATH + "/" + new_filename)
    compactor.notify_changes()