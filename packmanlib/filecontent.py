import gzip
import hashlib
import io
import tempfile
from pathlib import Path

from packmanlib import PackmanError
from packmanlib.vosconstants import GZ_EXT


class FileContent:
    def __init__(self, value=None, storage_path=None, hint_name='', db=False):
        self.value = value
        self.filepath = None
        self.db = db
        if storage_path:
            if db:
                digest = hashlib.sha256(value).hexdigest()
                dir = storage_path / Path( digest[-4:] )
                self.filepath = (dir / digest).with_suffix( GZ_EXT )
                dir.mkdir(parents=True, exist_ok=True )
            else:
                with tempfile.NamedTemporaryFile(delete=False, dir=storage_path, prefix=hint_name+'_') as fp:
                    self.filepath = Path(fp.name)
        self.set_value(value)

    def uses_storage(self) -> bool:
        return self.filepath is not None
    
    def get_storage_info(self) -> str:
        if self.filepath is None:
            raise PackmanError(f"Attempt to retrieve storage name on volatile file content")
        return self.filepath.name, self.filepath.stat().st_size

    def set_value(self, value):
        if self.uses_storage():
            if not self.db or not self.filepath.exists():
                self.get_writer().write(value)
        self.value = value

    def get_value(self):
        if not self.value and self.uses_storage():
            self.value = self.get_reader().read()
        return self.value

    def get_reader(self):
        if self.uses_storage():
            if self.db:
                return gzip.open(self.filepath, 'rb')
            else:
                return self.filepath.open("rb")
        if self.value:
            return io.BufferedReader(io.BytesIO(self.value))
        return None

    def get_writer(self):
        if self.uses_storage():
            if self.db:
                return gzip.open(self.filepath, 'wb')
            else:
                return self.filepath.open("wb")
        if self.value:
            return io.BufferedWriter(io.BytesIO(self.value))
        return None

    def get_value_str(self):
        return self.get_value().decode()

    def destroy(self):
        if self.uses_storage():
            self.filepath.unlink(missing_ok=True)
        self.value = None
        self.filepath = None

    def __getstate__(self):
        # override pickle serialization
        if self.filepath:
            # clear in memory value if stored on disk
            self.value = None
        return self.__dict__
