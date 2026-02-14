import curses
import os
from pathlib import Path
from typing import List, Optional, Any

from nctaged.ui.colors import Colors
from nctaged.core.music import MusicFile
from nctaged.core.player import MPVController
from nctaged.ui.table import TableEditor
from nctaged.ui.browser import FileBrowser
from nctaged.ui.command import CommandMode
from nctaged.utils.undo import undo_manager

class SuperID3Editor:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.colors = Colors()
        self.colors.setup()
        
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.colors = Colors()
        self.colors.setup()
        
        # MPV kaldırıldı
        self.browser = FileBrowser(stdscr, self.colors)
        self.table_editor = None
        self.command_mode = CommandMode(stdscr, self.colors, self.browser)
        
        # SuperID3Editor'un browser ve table'a mesaj gösterme yeteneği kazandırması
        self.browser.show_message = self.show_message
        
        self.mode = 'browser' # 'browser', 'table', 'command'
        self.prev_mode = None
        self.running = True
        self.message = ""
        self.message_time = 0

    def show_message(self, text, error=False):
        self.message = text
        self.message_time = os.times().elapsed if hasattr(os, 'times') else 0
        # Basitlik için TableEditor'daki gibi time kullanabiliriz
        import time
        self.message_time = time.time()
        self.message_is_error = error
        if self.table_editor:
            self.table_editor.show_message(text, error)

    def run(self):
        curses.curs_set(0)
        self.stdscr.nodelay(True)
        
        while self.running:
            self.stdscr.erase()
            
            # Üst bilgi çubuğu
            height, width = self.stdscr.getmaxyx()
            title = " SuperID3Editor v1.0 - MP3 Etiket Düzenleyici "
            if width > 0:
                try:
                    display_title = title.center(width)
                    self.stdscr.addstr(0, 0, display_title[:width-1], self.colors.SELECTED | curses.A_BOLD)
                except curses.error:
                    pass

            # Arkaplanı çiz (Komut modunda olsak bile alttakini göster)
            draw_mode = self.mode
            if draw_mode == 'command':
                draw_mode = self.prev_mode

            if draw_mode == 'browser':
                self.browser.draw()
            elif draw_mode == 'table':
                if self.table_editor:
                    self.table_editor.draw()
            
            if self.command_mode.active:
                self.command_mode.draw()
                curses.curs_set(1)
            else:
                curses.curs_set(0)

            self.stdscr.refresh()
            
            # Input handling
            try:
                char = self.stdscr.get_wch()
            except curses.error:
                char = None
            except KeyboardInterrupt:
                break
            
            if char:
                # Karakter veya özel tuş
                if isinstance(char, str):
                    k = ord(char)
                else:
                    k = char
                
                self.handle_input(k)
            
            import time
            time.sleep(0.01)

    def handle_input(self, k):
        if self.command_mode.active:
            res = self.command_mode.handle_input(k)
            if res:
                if res == 'quit':
                    self.running = False
                elif res == 'cancel':
                    self.mode = self.prev_mode
                elif isinstance(res, tuple):
                    cmd_type, val = res
                    if cmd_type == 'search':
                        pass # Search TableEditor içinde apply_filter ile yapılıyor zaten
                    elif cmd_type == 'cd':
                        self.browser.current_dir = Path(val)
                        self.browser._refresh_items()
                        self.mode = 'browser'
                    elif isinstance(val, bool): # (msg, is_error)
                        self.show_message(res[0], res[1])
                        self.mode = self.prev_mode
                return

        if self.mode == 'browser':
             res = self.browser.handle_input(k)
             if res == 'quit':
                 self.running = False
             elif res == 'enter_table':
                 files = self.browser.get_selected_music_files()
                 if files:
                     self.table_editor = TableEditor(self.stdscr, self.colors, files)
                     self.mode = 'table'
                 else:
                     self.show_message("Seçili MP3 dosyası yok!", error=True)
             elif res == 'command':
                 self.prev_mode = 'browser'
                 self.mode = 'command'
                 self.command_mode.set_type('command', self.browser)
                 self.command_mode.show()
             elif res == 'rename_shortcut':
                 self.prev_mode = 'browser'
                 self.mode = 'command'
                 self.command_mode.set_type('command', self.browser)
                 self.command_mode.show()
                 self.command_mode.buffer = ":rename "
                 self.command_mode.cursor_pos = len(self.command_mode.buffer)

        elif self.mode == 'table':
             res = self.table_editor.handle_input(k)
             if res == 'quit':
                 self.mode = 'browser'
             elif res == 'command':
                 self.prev_mode = 'table'
                 self.mode = 'command'
                 self.command_mode.set_type('command', self.table_editor)
                 self.command_mode.show()
             elif res == 'rename_shortcut':
                 self.prev_mode = 'table'
                 self.mode = 'command'
                 self.command_mode.set_type('command', self.table_editor)
                 self.command_mode.show()
                 self.command_mode.buffer = ":rename "
                 self.command_mode.cursor_pos = len(self.command_mode.buffer)
             elif res == 'search':
                 self.prev_mode = 'table'
                 self.mode = 'command'
                 self.command_mode.set_type('search', self.table_editor)
                 self.command_mode.show()
             elif res == 'meta_editor':
                 # Opsiyonel: Gelecekte eklenecek olan tam ekran meta editörü
                 self.show_message("Meta Editor yakında eklenecek...")
        
        # Global Kısayollar (her modda çalışsın)
        # Ancak Table edit modundaysa çalışma (yazı yazılıyor)
        if not self.command_mode.active and not (self.mode == 'table' and self.table_editor and self.table_editor.mode == 'edit'):
            if k == ord('u'): # Undo
                msg, is_error = undo_manager.undo()
                self.show_message(msg, is_error)
            elif k == ord('i') and self.mode == 'table' and self.table_editor: # Info Panel Toggle
                self.table_editor.info_panel.active = not self.table_editor.info_panel.active
