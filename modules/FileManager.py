class FileManager() :
    def __init__(self, _base_dir = None) :
        from config import BASE_DIR
        self._base_dir = _base_dir or BASE_DIR

        

