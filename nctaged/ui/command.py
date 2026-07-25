import curses
import os
import shutil
from pathlib import Path
import unicodedata
from typing import List, Optional, Any
from nctaged.ui.colors import Colors
from nctaged.core.music import MusicFile
from nctaged.utils.undo import undo_manager, MetadataAction, RenameAction, CoverAction
from nctaged.utils.templates import RenameTemplates

class CommandMode:
    # Komut listesini tanımla
    COMMAND_LIST = [
        'w', 'wq', 'q', 'q!', 'quit', 'cd', 'sort', 'auto', 'autonumber',
        'ren', 'rename', 'tag', 'help', 'h', 'cover', 'autocover'
    ]
    TAG_FIELDS = ['title', 'artist', 'album', 'track_num', 'year', 'genre', 'comment', 'composer']

    def __init__(self, stdscr, colors: Colors, context):
        self.stdscr = stdscr
        self.colors = colors
        self.context = context # TableEditor veya FileBrowser
        self.buffer = ":"
        self.cursor_pos = 1
        self.history = []
        self.history_index = -1
        self.history_saved_buffer = ""
        self.active = False
        self.type = 'command' # 'command' veya 'search'
        # Tab completion state
        self.completion_matches = []
        self.completion_index = -1
        self.completion_original = ""

    def set_type(self, mode_type, context):
        self.type = mode_type
        self.context = context
        if mode_type == 'search':
            self.buffer = "/"
        else:
            self.buffer = ":"
        self.cursor_pos = len(self.buffer)

    def show(self):
        self.active = True

    def hide(self):
        self.active = False
        self.buffer = ":"
        self.cursor_pos = 1
        self.history_index = -1
        self.history_saved_buffer = ""
        self._reset_completion()

    def draw(self):
        if not self.active: return
        try:
            height, width = self.stdscr.getmaxyx()
            y = height - 1
            self.stdscr.move(y, 0)
            self.stdscr.clrtoeol()
            
            # Son hücreye yazmayı önlemek için -1
            display_text = self.buffer[:width-1].replace('\0', '')
            self.stdscr.addstr(y, 0, display_text, self.colors.SPECIAL | curses.A_BOLD)
            
            # Tamamlama önerileri varsa göster
            if self.type == 'command' and self.completion_matches and len(self.completion_matches) > 1:
                # Bir üst satırda önerileri göster
                suggestions_y = height - 2
                self.stdscr.move(suggestions_y, 0)
                self.stdscr.clrtoeol()
                
                # Maksimum 5 öneri göster
                visible_matches = self.completion_matches[:5]
                suggestions_text = " Öneriler: " + ", ".join(visible_matches)
                if len(self.completion_matches) > 5:
                    suggestions_text += f" (+{len(self.completion_matches) - 5} daha)"
                
                try:
                    self.stdscr.addstr(suggestions_y, 0, suggestions_text[:width-1], 
                                     self.colors.SECONDARY | curses.A_DIM)
                except curses.error:
                    pass
            
            # Kursörü güvenli bir yere taşı
            safe_cursor_pos = min(self.cursor_pos, width - 1)
            self.stdscr.move(y, safe_cursor_pos)
        except curses.error:
            pass

    def handle_input(self, k):
        if k == 27: # ESC
            self.hide()
            return 'cancel'
        elif k in [10, 13, curses.KEY_ENTER]:
            result = self.execute()
            self.hide()
            return result
        elif k == 9: # TAB
            if self.type == 'command':
                self._handle_tab_completion()
            return None
        elif k == curses.KEY_UP:
            if self.type == 'command' and self.history:
                if self.history_index == -1:
                    self.history_saved_buffer = self.buffer
                    self.history_index = len(self.history) - 1
                elif self.history_index > 0:
                    self.history_index -= 1
                self.buffer = ":" + self.history[self.history_index]
                self.cursor_pos = len(self.buffer)
                self._reset_completion()
            return None
        elif k == curses.KEY_DOWN:
            if self.type == 'command' and self.history_index != -1:
                if self.history_index < len(self.history) - 1:
                    self.history_index += 1
                    self.buffer = ":" + self.history[self.history_index]
                else:
                    self.history_index = -1
                    self.buffer = self.history_saved_buffer if self.history_saved_buffer else ":"
                self.cursor_pos = len(self.buffer)
                self._reset_completion()
            return None
        elif k == curses.KEY_BACKSPACE or k == 127 or k == 8:
            if self.cursor_pos > 1:
                self.buffer = self.buffer[:self.cursor_pos-1] + self.buffer[self.cursor_pos:]
                self.cursor_pos -= 1
                self._reset_completion()
            elif self.cursor_pos == 1:
                self.hide()
                return 'cancel'
        elif k == curses.KEY_LEFT:
            if self.cursor_pos > 1:
                self.cursor_pos -= 1
                self._reset_completion()
        elif k == curses.KEY_RIGHT:
            if self.cursor_pos < len(self.buffer):
                self.cursor_pos += 1
                self._reset_completion()
        else:
            try:
                char = chr(k)
                if unicodedata.category(char) != 'Cc':
                    self.buffer = self.buffer[:self.cursor_pos] + char + self.buffer[self.cursor_pos:]
                    self.cursor_pos += 1
                    self._reset_completion()
            except ValueError:
                pass
        return None

    def execute(self):
        cmd_line = self.buffer[1:].strip()
        if not cmd_line: return None

        if self.type == 'command':
            if not self.history or self.history[-1] != cmd_line:
                self.history.append(cmd_line)
            self.history_index = -1

        if self.type == 'search':
            if hasattr(self.context, 'apply_filter'):
                self.context.apply_filter(cmd_line)
            return ('search', cmd_line)

        parts = cmd_line.split()
        command = parts[0].lower()
        args = parts[1:]

        # Hedef dosyaları belirle (seçili olanlar veya tümü)
        target_files = []
        if hasattr(self.context, 'get_selected_music_files'):
            target_files = self.context.get_selected_music_files()
        elif hasattr(self.context, 'filtered_files'):
             target_files = [f for f in self.context.filtered_files if f.selected]
             if not target_files:
                 target_files = self.context.filtered_files

        if command in ['q', 'quit', 'q!']:
            return 'quit'
        elif command == 'w':
            count = 0
            # Context'e göre kaydet
            files_to_save = []
            if hasattr(self.context, 'files'):
                files_to_save = self.context.files
            elif hasattr(self.context, 'get_selected_music_files'):
                files_to_save = self.context.get_selected_music_files()
            
            for f in files_to_save:
                if f.modified and f.save():
                    count += 1
            return (f"{count} dosya kaydedildi", False)
        elif command == 'wq':
            self.buffer = ":w"
            self.execute()
            return 'quit'
        elif command == 'cd':
            path = args[0] if args else "~"
            path = os.path.expanduser(path)
            if os.path.isdir(path):
                return ('cd', path)
            return ("Hata: Dizin bulunamadı", True)
        elif command in ['ren', 'rename']:
            if args and (args[0] == '-h' or args[0] == '--help'):
                return (RenameTemplates.get_help_text(), False)
            
            template = None
            if not args:
                # Şablon seçme menüsü göster
                template = self._show_template_selection(target_files)
                if not template:
                    return None # İptal edildi
            elif args[0] == '-t' and len(args) >= 2:
                template = RenameTemplates.get_template(args[1])
            elif not args[0].startswith('-'):
                template = ' '.join(args)
            
            if not template:
                 return "Geçersiz şablon veya işlem iptal edildi.", False
            
            # Undo kaydı için öncesini sakla
            rename_data = []
            for f in target_files:
                rename_data.append((f, f.path))

            result_msg, is_error = self._apply_rename(target_files, template)
            
            if not is_error:
                # Sadece gerçekten değişenleri kaydet
                undo_changes = []
                for f, old_path in rename_data:
                    if f.path != old_path:
                        undo_changes.append((f, old_path, f.path))
                if undo_changes:
                    undo_manager.push(RenameAction(f"Rename: {template}", undo_changes))
                
                # Context (FileBrowser) yenile
                if hasattr(self.context, '_refresh_items'):
                    self.context._refresh_items()
            
            return result_msg, is_error
            
        elif command == 'tag':
            if len(args) >= 2:
                field = args[0]
                value = ' '.join(args[1:])
                
                # Undo kaydı
                undo_changes = []
                for f in target_files:
                    undo_changes.append((f, {field: f.get_field(field)}))
                undo_manager.push(MetadataAction(f"Tag: {field}={value}", undo_changes))

                count = 0
                for f in target_files:
                    if f.set_field(field, value):
                        count += 1
                return f"{count} dosyada '{field}' alanı güncellendi.", False
            else:
                return "Kullanım: :tag <alan> <değer> (Örn: :tag genre Rock)", False
        elif command == 'cover':
            if not target_files:
                return "Kapak işlemi için dosya seçili değil.", False
            if not args:
                # Kapak göster (ilk seçili dosyanın kapağını çıkar)
                f = target_files[0]
                data = f.get_cover_data()
                if not data:
                    return "Kapak bulunamadı!", False
                
                # Geçici dosyaya kaydet ve aç
                temp_img = tempfile.mktemp(suffix='.jpg', prefix='superid3_cover_')
                with open(temp_img, 'wb') as img_file:
                    img_file.write(data)
                
                # Resim görüntüleyiciyi başlat (arka planda)
                try:
                    # Linux için xdg-open genelde en iyisidir
                    subprocess.Popen(['xdg-open', temp_img], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
                    return f"Kapak açıldı: {f.filename}", False
                except Exception:
                    return "Resim görüntüleyici başlatılamadı!", False
            else:
                # Kapak ayarla
                img_path = args[0]
                
                # Undo kaydı için öncesini sakla
                undo_changes = []
                for f in target_files:
                    old_data = f.get_cover_data()
                    old_mime = None
                    covers = f.get_cover_info()
                    if covers:
                        old_mime = covers[0]['mime']
                    undo_changes.append((f, old_data, old_mime))
                undo_manager.push(CoverAction(f"Kapak: {Path(img_path).name}", undo_changes))

                updated = 0
                for f in target_files:
                    if f.set_cover(img_path):
                        updated += 1
                return f"{updated} dosyaya kapak eklendi.", False
        elif command == 'autocover':
            if not target_files:
                return "Kapak işlemi için dosya seçili değil.", False
            
            # Undo kaydı için öncesini sakla
            undo_changes = []
            for f in target_files:
                old_data = f.get_cover_data()
                old_mime = None
                covers = f.get_cover_info()
                if covers:
                     old_mime = covers[0]['mime']
                undo_changes.append((f, old_data, old_mime))
            
            updated = 0
            for f in target_files:
                img_path = f.find_local_cover()
                if img_path and f.set_cover(str(img_path)):
                    updated += 1
            
            if updated > 0:
                undo_manager.push(CoverAction("Otomatik Kapak", undo_changes))
                return f"{updated} dosyaya otomatik kapak eklendi.", False
            else:
                return "Uygun kapak dosyası bulunamadı.", True
                
        elif command in ['auto', 'autonumber']:
            if not target_files:
                return "İşlem için dosya seçili değil.", False
            
            # Dosyaları isme göre sırala (Track numarası sıralaması için güvenilir olmayabilir, isme güvenelim)
            sorted_files = sorted(target_files, key=lambda x: x.filename)
            
            # Undo kaydı
            undo_changes = []
            for f in sorted_files:
                undo_changes.append((f, {'track_num': f.get_field('track_num')}))
            undo_manager.push(MetadataAction("Otomatik Numaralandırma", undo_changes))
            
            count = 0
            for i, f in enumerate(sorted_files, 1):
                # Toplam sayıya göre padding yap (örn. 10+ dosya varsa 01, 02...)
                padding = max(2, len(str(len(sorted_files))))
                val = str(i).zfill(padding)
                
                if f.set_field('track_num', val):
                    count += 1
            return f"{count} dosya numaralandırıldı.", False

        return (f"Bilinmeyen komut: {command}", True)

    def _apply_rename(self, files: List[MusicFile], pattern: str):
        renamed = 0
        errors = []
        for f in files:
            try:
                new_name = f.apply_pattern(pattern)
                new_path = f.path.parent / new_name
                if new_path == f.path: continue
                
                if new_path.exists():
                    errors.append(f"{f.filename}: Hedef zaten var")
                    continue
                
                f.path.rename(new_path)
                f.update_path(new_path)
                renamed += 1
            except Exception as e:
                errors.append(f"{f.filename}: {str(e)}")
        
        msg = f"{renamed} dosya yeniden adlandırıldı."
        if errors:
            msg += f" ({len(errors)} hata)"
        return (msg, len(errors) > 0)

    def _reset_completion(self):
        """Tab completion durumunu sıfırla"""
        self.completion_matches = []
        self.completion_index = -1
        self.completion_original = ""

    def _find_matches(self, prefix: str) -> List[str]:
        """Verilen prefix ile eşleşen komutları bul"""
        if not prefix:
            return []
        return [cmd for cmd in self.COMMAND_LIST if cmd.startswith(prefix.lower())]

    def _find_arg_matches(self, cmd_name: str, arg_prefix: str) -> List[str]:
        """Verilen komut ve argüman prefix'i için eşleşmeleri bul"""
        if cmd_name == 'tag':
            return [field for field in self.TAG_FIELDS if field.startswith(arg_prefix.lower())]
        elif cmd_name == 'cd':
            path_str = os.path.expanduser(arg_prefix)
            if not path_str:
                path_str = "."
            
            if os.path.isdir(path_str) and not arg_prefix.endswith('/'):
                parent_dir = path_str
                prefix_name = ""
            else:
                parent_dir = os.path.dirname(path_str) or "."
                prefix_name = os.path.basename(path_str)
            
            matches = []
            if os.path.isdir(parent_dir):
                try:
                    for entry in os.listdir(parent_dir):
                        if entry.startswith(prefix_name):
                            full_p = os.path.join(parent_dir, entry)
                            if os.path.isdir(full_p):
                                dir_prefix = os.path.dirname(arg_prefix)
                                if dir_prefix:
                                    rel_path = os.path.join(dir_prefix, entry)
                                else:
                                    rel_path = entry
                                matches.append(rel_path + "/")
                except Exception:
                    pass
            return matches
        return []

    def _handle_tab_completion(self):
        """Tab tuşu ile komut ve argüman tamamlama"""
        cmd_text = self.buffer[1:]
        
        # İlk tab: eşleşmeleri bul
        if self.completion_index == -1:
            self.completion_original = cmd_text
            
            if ' ' not in cmd_text:
                # Komut adı tamamlama
                self.completion_matches = self._find_matches(cmd_text)
                if not self.completion_matches:
                    return
                self.completion_index = 0
                completed = self.completion_matches[self.completion_index]
                self.buffer = ":" + completed
            else:
                # Argüman tamamlama
                parts = cmd_text.split(' ', 1)
                cmd_name = parts[0].lower()
                arg_prefix = parts[1]
                
                # Sadece ilk argüman alanında çalışalım (örn: :tag <alan> <değer>)
                if ' ' in arg_prefix and cmd_name == 'tag':
                    return
                    
                matches = self._find_arg_matches(cmd_name, arg_prefix)
                if not matches:
                    return
                self.completion_matches = matches
                self.completion_index = 0
                completed_arg = self.completion_matches[self.completion_index]
                self.buffer = f":{cmd_name} {completed_arg}"
        else:
            # Sonraki tab: bir sonraki eşleşmeye geç
            if not self.completion_matches:
                return
            self.completion_index = (self.completion_index + 1) % len(self.completion_matches)
            
            if ' ' not in self.completion_original:
                completed = self.completion_matches[self.completion_index]
                self.buffer = ":" + completed
            else:
                parts = self.completion_original.split(' ', 1)
                cmd_name = parts[0].lower()
                completed_arg = self.completion_matches[self.completion_index]
                self.buffer = f":{cmd_name} {completed_arg}"

        self.cursor_pos = len(self.buffer)

    def _show_template_selection(self, example_files) -> Optional[str]:
        """Şablon seçimi için basit bir menü gösterir."""
        templates = RenameTemplates.list_templates()
        if not templates: return None

        height, width = self.stdscr.getmaxyx()
        
        # Pencere boyutlarını hesapla
        menu_h = len(templates) + 4
        menu_w = int(width * 0.8)
        start_y = (height - menu_h) // 2
        start_x = (width - menu_w) // 2
        
        try:
            win = curses.newwin(menu_h, menu_w, start_y, start_x)
            win.box()
            win.keypad(True)
        except:
             return None

        win.addstr(0, 2, " Yeniden Adlandırma Şablonu Seç ", self.colors.HEADER)
        
        # Örnek dosya adı (ilk seçili dosyadan)
        preview_file = example_files[0] if example_files else None
        
        selected_idx = 0
        
        while True:
            for i, (name, pattern) in enumerate(templates):
                y = i + 2
                
                prefix = " [x] " if i == selected_idx else " [ ] "
                
                # Önizleme oluştur
                preview_text = ""
                if i == selected_idx and preview_file:
                    try:
                        preview_text = " -> " + RenameTemplates.preview(pattern, preview_file)
                    except: pass
                
                line = f"{prefix}{name}: {pattern}{preview_text}"
                
                attr = curses.A_NORMAL
                if i == selected_idx:
                    attr = self.colors.SELECTED | curses.A_BOLD
                
                try:
                    win.addstr(y, 2, line[:menu_w-4], attr)
                except: pass
            
            win.refresh()
            
            k = win.getch()
            
            if k == ord('q') or k == 27: # ESC
                return None
            elif k == curses.KEY_UP or k == ord('k'):
                selected_idx = (selected_idx - 1) % len(templates)
            elif k == curses.KEY_DOWN or k == ord('j'):
                selected_idx = (selected_idx + 1) % len(templates)
            elif k == 10 or k == 13: # Enter
                return templates[selected_idx][1] # Pattern döndür

        return None

