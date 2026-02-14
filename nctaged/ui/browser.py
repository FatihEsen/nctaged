import curses
import os
from pathlib import Path
from typing import List, Optional, Any
from nctaged.ui.colors import Colors
from nctaged.core.music import MusicFile

class FileBrowser:
    def __init__(self, stdscr, colors: Colors, initial_dir: str = "."):
        self.stdscr = stdscr
        self.colors = colors
        self.current_dir = Path(initial_dir).resolve()
        self.items = []
        self.cursor_idx = 0
        self.scroll_offset = 0
        self.selected_files = set()
        self._refresh_items()

    def _refresh_items(self):
        try:
            entries = sorted(list(self.current_dir.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
            # Gizli dosyaları filtrele (opsiyonel)
            self.items = [e for e in entries if not e.name.startswith('.')]
        except PermissionError:
            self.items = []
        self.cursor_idx = 0
        self.scroll_offset = 0

    def draw(self):
        try:
            height, width = self.stdscr.getmaxyx()
        except curses.error:
            return

        def safe_addstr(y, x, text, attr=curses.A_NORMAL):
            if y < 0 or y >= height or x < 0 or x >= width:
                return
            try:
                max_len = width - x - 1
                if max_len > 0:
                    try:
                        clean = text.replace('\0', '')
                        self.stdscr.addstr(y, x, clean[:max_len], attr)
                    except:
                        pass
            except curses.error:
                pass

        # Başlık: Geçerli dizin
        header = f" Dizin: {self.current_dir} "
        safe_addstr(1, 0, header, self.colors.HEADER)
        
        # Liste çizimi
        max_rows = height - 4
        visible_items = self.items[self.scroll_offset : self.scroll_offset + max_rows]
        
        for i, item in enumerate(visible_items):
            abs_idx = i + self.scroll_offset
            y = 2 + i
            
            prefix = "[D] " if item.is_dir() else "    "
            name = item.name
            
            attr = curses.A_NORMAL
            if item.is_dir():
                 attr = self.colors.SUCCESS
            
            if abs_idx == self.cursor_idx:
                attr = self.colors.SELECTED | curses.A_BOLD
            
            if str(item) in self.selected_files:
                attr |= curses.A_UNDERLINE
                if abs_idx != self.cursor_idx:
                    attr |= self.colors.SPECIAL

            line = f" {prefix}{name}"
            safe_addstr(y, 0, line.ljust(width-1), attr)

        # Footer: Yardım satırı
        help_text = " [Enter]Klasör/Tablo [Space]Seç [r]Adlandır [^A]Tümü [g]Tahmin [s/S]Sırala [:]Komut [q]Çık"
        safe_addstr(height-1, 0, help_text, self.colors.SECONDARY)

    def handle_input(self, k):
        height, _ = self.stdscr.getmaxyx()
        max_rows = height - 4

        if k == curses.KEY_UP or k == ord('k'):
            if self.cursor_idx > 0:
                self.cursor_idx -= 1
                if self.cursor_idx < self.scroll_offset:
                    self.scroll_offset = self.cursor_idx
        elif k == curses.KEY_DOWN or k == ord('j'):
            if self.cursor_idx < len(self.items) - 1:
                self.cursor_idx += 1
                if self.cursor_idx >= self.scroll_offset + max_rows:
                    self.scroll_offset = self.cursor_idx - max_rows + 1
        elif k == ord(' ') or k == curses.KEY_IC: # INS veya Space
            if self.items:
                path_str = str(self.items[self.cursor_idx])
                if path_str in self.selected_files:
                    self.selected_files.remove(path_str)
                else:
                    self.selected_files.add(path_str)
        elif k == 1: # Ctrl+A
            all_paths = [str(i) for i in self.items if not i.is_dir()]
            if all(p in self.selected_files for p in all_paths):
                for p in all_paths: self.selected_files.remove(p)
            else:
                for p in all_paths: self.selected_files.add(p)
        elif k == ord('\n') or k == 10 or k == 13 or k == curses.KEY_RIGHT or k == ord('l'):
            if self.items:
                item = self.items[self.cursor_idx]
                if item.is_dir():
                    self.current_dir = item
                    self._refresh_items()
                else:
                    # MP3 ise tabloya geçiş için sinyal ver (SuperID3Editor'a)
                    if item.suffix.lower() == '.mp3':
                        return 'enter_table'
        elif k == ord('g'): # Tahmin et (Guess)
            if self.selected_files:
                count = 0
                for path_str in list(self.selected_files):
                    f = MusicFile(path_str)
                    if f.guess_from_filename():
                        if f.save():
                            count += 1
                self.show_message(f"{count} dosya tahmin edildi ve kaydedildi")
        elif k == ord(':'):
            return 'command'
        elif k == ord('r'):
            return 'rename_shortcut'
        elif k == ord('h') or k == curses.KEY_LEFT:
            # Daima bir üst dizine çık
            parent = self.current_dir.parent
            if parent != self.current_dir:
                self.current_dir = parent
                self._refresh_items()
        elif k == ord('q'):
            return 'quit'
        
        return True

    def show_message(self, msg, error=False):
        # SuperID3Editor tarafından atanacak
        pass
    
    def get_selected_music_files(self) -> List[MusicFile]:
        """Seçili dosyaları döndürür. Hiç seçim yoksa klasördeki tüm MP3leri döndürür."""
        files = []
        
        # Eğer manuel seçim (Space ile) varsa sadece onları al
        if self.selected_files:
            for path_str in self.selected_files:
                p = Path(path_str)
                if p.exists() and p.suffix.lower() == '.mp3':
                    files.append(MusicFile(path_str))
            if files:
                return files

        # Seçim yoksa; kursör bir klasörün üzerindeyse o klasörün içini, 
        # değilse mevcut dizinin içindeki tüm MP3leri al
        target_dir = self.current_dir
        if self.items and self.cursor_idx < len(self.items):
            item = self.items[self.cursor_idx]
            if item.is_dir():
                target_dir = item

        for p in sorted(target_dir.glob('*.mp3'), key=lambda x: x.name.lower()):
             files.append(MusicFile(str(p)))
                
        return files
