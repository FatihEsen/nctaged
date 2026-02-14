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
        self.history_positions = {} # {path: (cursor_idx, scroll_offset)}
        self._refresh_items()

    def _refresh_items(self):
        # Mevcut konumu kaydet (varsa)
        if hasattr(self, 'current_dir'):
             # Geriye doğru gidiyorsak (parent directory), bu kaydetme işlemi 
             # handle_input içinde yapılmalıydı ama burada da garantilemek iyi olabilir.
             # Ancak refresh çağrıldıysa current_dir zaten değişmiştir.
             # O yüzden kaydetme işini navigasyon anında yapacağız.
             pass

        try:
            entries = sorted(list(self.current_dir.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
            # Gizli dosyaları filtrele (opsiyonel)
            self.items = [e for e in entries if not e.name.startswith('.')]
        except PermissionError:
            self.items = []
        
        # Konumu geri yükle veya sıfırla
        if self.current_dir in self.history_positions:
            self.cursor_idx, self.scroll_offset = self.history_positions[self.current_dir]
            # Liste boyutu değişmiş olabilir, sınırları kontrol et
            if self.cursor_idx >= len(self.items):
                self.cursor_idx = max(0, len(self.items) - 1)
            # Scroll offset'i de ayarla (basitçe)
        else:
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

        # Sütun Genişlikleri (Oransal: 20% - 40% - 40%)
        col1_w = int(width * 0.2)
        col2_w = int(width * 0.4)
        col3_w = width - col1_w - col2_w
        
        col1_x = 0
        col2_x = col1_w
        col3_x = col1_w + col2_w

        # Yardım Footer
        help_text = " [Enter]Gezin/Seç [Space]Seç [r]Adlandır [^A]Tümü [g]Tahmin [s/S]Sırala [:]Komut [q]Çık"
        try:
            safe_addstr(height-1, 0, help_text[:width-1], self.colors.SECONDARY)
        except: pass
        
        content_height = height - 2 # Footer ve Padding için

        # --- Sütun 1: Parent Dizin ---
        parent = self.current_dir.parent
        if parent != self.current_dir: # Root değilse
            try:
                # Parent içeriğini hızlıca al
                entries = sorted(list(parent.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
                entries = [e for e in entries if not e.name.startswith('.')]
                
                # Parent dizindeki yerimizi bul (Current dir'in indexi)
                parent_idx = 0
                for i, e in enumerate(entries):
                    if e.name == self.current_dir.name:
                        parent_idx = i
                        break
                
                # Scroll (Parent) - Ortalamaya çalış
                p_scroll = max(0, parent_idx - (content_height // 2))
                
                for i in range(content_height):
                    idx = p_scroll + i
                    if idx >= len(entries): break
                    
                    item = entries[idx]
                    y = i
                    
                    prefix = "/" if item.is_dir() else " "
                    txt = f"{prefix}{item.name}"
                    attr = self.colors.SECONDARY
                    if item.is_dir(): attr |= curses.A_DIM
                    
                    if idx == parent_idx:
                        attr = self.colors.HEADER | curses.A_BOLD
                    
                    safe_addstr(y, col1_x, txt[:col1_w-1], attr)
                    
                # Ayırıcı çizgi
                for y in range(content_height):
                    safe_addstr(y, col1_x + col1_w - 1, "│", self.colors.SECONDARY)

            except Exception:
                pass

        # --- Sütun 2: Mevcut Dizin (Aktif) ---
        # Başlık (Path)
        # safe_addstr(0, col2_x, f" {self.current_dir.name}/ ", self.colors.HEADER)
        
        visible_items = self.items[self.scroll_offset : self.scroll_offset + content_height]
        selected_preview_item = None
        
        for i, item in enumerate(visible_items):
            abs_idx = i + self.scroll_offset
            y = i
            
            prefix = "/" if item.is_dir() else " "
            name = item.name
            
            attr = curses.A_NORMAL
            if item.is_dir():
                 attr = self.colors.SUCCESS
            
            if abs_idx == self.cursor_idx:
                attr = self.colors.SELECTED | curses.A_BOLD
                selected_preview_item = item # 3. sütun için
            
            if str(item) in self.selected_files:
                attr |= curses.A_UNDERLINE
                if abs_idx != self.cursor_idx:
                    attr |= self.colors.SPECIAL

            line = f" {prefix}{name}"
            safe_addstr(y, col2_x, line.ljust(col2_w-1), attr)

        # Ayırıcı çizgi
        for y in range(content_height):
            safe_addstr(y, col2_x + col2_w - 1, "│", self.colors.SECONDARY)

        # --- Sütun 3: Önizleme ---
        if selected_preview_item:
            y = 0
            if selected_preview_item.is_dir():
                try:
                    entries = sorted(list(selected_preview_item.iterdir()), key=lambda x: (not x.is_dir(), x.name.lower()))
                    entries = [e for e in entries if not e.name.startswith('.')]
                    
                    safe_addstr(y, col3_x + 1, f"📂 {selected_preview_item.name}/", self.colors.HEADER)
                    y += 1
                    safe_addstr(y, col3_x + 1, "─" * (col3_w-2), self.colors.SECONDARY)
                    y += 1
                    
                    for i in range(min(len(entries), content_height - 5)):
                        e = entries[i]
                        prefix = "/" if e.is_dir() else " "
                        safe_addstr(y, col3_x + 1, f"{prefix}{e.name}"[:col3_w-2], self.colors.SECONDARY if e.is_dir() else curses.A_DIM)
                        y += 1
                        
                    if len(entries) > content_height - 5:
                         safe_addstr(y, col3_x + 1, "...", curses.A_DIM)

                except PermissionError:
                    safe_addstr(y, col3_x + 1, "Erişim Reddedildi", self.colors.WARNING)
            else:
                # Dosya Önizleme
                safe_addstr(y, col3_x + 1, f"📄 {selected_preview_item.name}", self.colors.HEADER)
                y += 2
                
                try:
                    stat = selected_preview_item.stat()
                    size_mb = stat.st_size / (1024*1024)
                    safe_addstr(y, col3_x + 1, f"Boyut: {size_mb:.2f} MB", self.colors.SECONDARY)
                    y += 1
                    
                    if selected_preview_item.suffix.lower() == '.mp3':
                        try:
                            f = MusicFile(str(selected_preview_item))
                            tech = f.get_technical_info()
                            
                            safe_addstr(y, col3_x + 1, f"Süre: {tech['duration']}", self.colors.SECONDARY)
                            y += 1
                            safe_addstr(y, col3_x + 1, f"Bitrate: {tech['bitrate']}", self.colors.SECONDARY)
                            y += 2
                            
                            tags = [
                                ('Title', f.get_field('title')),
                                ('Artist', f.get_field('artist')),
                                ('Album', f.get_field('album')),
                                ('Year', f.get_field('year')),
                                ('Track', f.get_field('track_num'))
                            ]
                            
                            for label, val in tags:
                                if val:
                                    safe_addstr(y, col3_x + 1, f"{label}:", self.colors.SECONDARY)
                                    safe_addstr(y, col3_x + 9, f"{val[:col3_w-10]}", curses.A_BOLD)
                                    y += 1
                                    
                        except Exception:
                            safe_addstr(y, col3_x + 1, "Meta veri okunamadı", curses.A_DIM)
                            
                except Exception:
                     pass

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
                    # Girmeden önce mevcut konumu kaydet
                    self.history_positions[self.current_dir] = (self.cursor_idx, self.scroll_offset)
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
                # Çıkmadan önce mevcut konumu kaydet (geri dönersek diye)
                self.history_positions[self.current_dir] = (self.cursor_idx, self.scroll_offset)
                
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
