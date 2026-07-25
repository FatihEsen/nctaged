import unittest
from unittest.mock import MagicMock
from nctaged.ui.command import CommandMode

class TestCommandMode(unittest.TestCase):
    def setUp(self):
        self.mock_stdscr = MagicMock()
        self.mock_colors = MagicMock()
        self.mock_context = MagicMock()
        self.cmd = CommandMode(self.mock_stdscr, self.mock_colors, self.mock_context)

    def test_history_navigation(self):
        # Execute commands
        self.cmd.buffer = ":tag artist Queen"
        self.cmd.execute()
        self.cmd.hide()
        
        self.cmd.buffer = ":ren %track% - %title%"
        self.cmd.execute()
        self.cmd.hide()

        self.assertEqual(len(self.cmd.history), 2)
        self.assertEqual(self.cmd.history, ["tag artist Queen", "ren %track% - %title%"])

        # Test KEY_UP (259 in curses KEY_UP or curses.KEY_UP)
        import curses
        self.cmd.handle_input(curses.KEY_UP)
        self.assertEqual(self.cmd.buffer, ":ren %track% - %title%")

        self.cmd.handle_input(curses.KEY_UP)
        self.assertEqual(self.cmd.buffer, ":tag artist Queen")

        # Test KEY_DOWN
        self.cmd.handle_input(curses.KEY_DOWN)
        self.assertEqual(self.cmd.buffer, ":ren %track% - %title%")

        self.cmd.handle_input(curses.KEY_DOWN)
        self.assertEqual(self.cmd.buffer, ":")

    def test_tag_argument_completion(self):
        # Type ":tag a" and press TAB (9)
        self.cmd.buffer = ":tag a"
        self.cmd.cursor_pos = len(self.cmd.buffer)
        self.cmd.handle_input(9) # TAB
        self.assertEqual(self.cmd.buffer, ":tag artist")

        # Press TAB again to cycle to "album"
        self.cmd.handle_input(9)
        self.assertEqual(self.cmd.buffer, ":tag album")

    def test_find_local_cover_patterns(self):
        from pathlib import Path
        from nctaged.core.music import MusicFile
        import tempfile, os

        with tempfile.TemporaryDirectory() as tmpdir:
            folder = Path(tmpdir)
            cover_file = folder / "AlbumArt.JPG"
            cover_file.write_bytes(b"\xff\xd8\xff") # dummy jpg header

            music_file = MusicFile.__new__(MusicFile)
            music_file.path = folder / "song.mp3"

            found = music_file.find_local_cover()
            self.assertIsNotNone(found)
            self.assertEqual(found.name, "AlbumArt.JPG")

if __name__ == '__main__':
    unittest.main()
