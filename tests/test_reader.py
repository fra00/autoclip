from autoclip.ingest.reader import read_clips


class TestReadClips:
    def test_skips_nonexistent(self):
        result = read_clips(["/nonexistent/file.mp4"])
        assert result == []

    def test_empty_input(self):
        result = read_clips([])
        assert result == []
