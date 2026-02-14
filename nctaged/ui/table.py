import curses
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple, Any
import unicodedata
from nctaged.core.music import MusicFile
from nctaged.ui.colors import Colors
from nctaged.utils.undo import undo_manager, MetadataAction
from nctaged.ui.info import InfoPanel

class TableEditor:
    COLUMNS = [
        ('track_num', 'No', 6),
        ('title', 'Başlık', 25),
        ('artist', 'Sanatçı', 20),
        ('album', 'Albüm', 20),
        ('album_artist', 'Albüm San.', 20),
        ('year', 'Yıl', 6),
        ('genre', 'Tür', 12),
    ]

    def __init__(self, stdscr, colors: Colors, files: List[MusicFile]):
        self.stdscr = stdscr
        self.colors = colors
        self.files = files
        self.filtered_files = list(files)
        self.cursor_row = 0
        self.cursor_col = 0
        self.scroll_offset = 0
        self.mode = 'view'
        self.edit_buffer = ""
        self.edit_cursor_idx = 0
        self.message = ""
        self.message_time = 0
        self.sort_column = 0
        self.sort_reverse = False
        self.filter_query = ""
        self._last_selected_row = -1
        self.info_panel = InfoPanel(stdscr, colors)
        # Ekran genişliği yeterliyse bilgi panelini otomatik aç
        try:
            height, width = stdscr.getmaxyx()
            self.info_panel.active = width > 100
        except:
            self.info_panel.active = False

    def show_message(self, text: str, error: bool = False):
        self.message = text
        self.message_time = datetime.now().timestamp()
        self.message_is_error = error

    def draw(self):
        try:
            height, width = self.stdscr.getmaxyx()
        except curses.error:
            return
        
        # Info panel aktifse genişliği ayarla
        effective_width = width - self.info_panel.width if self.info_panel.active else width
        
        def safe_addstr(y, x, text, attr=curses.A_NORMAL):
            if y < 0 or y >= height or x < 0 or x >= effective_width:
                return
            try:
                max_len = effective_width - x - 1
                if max_len > 0:
                    try:
                        clean_text = text.replace('\0', '')
                        self.stdscr.addstr(y, x, clean_text[:max_len], attr)
                    except:
                        pass
            except curses.error:
                 pass
        
        # Header çiz
        header_y = 1
        x = 0
        for i, (field, name, col_width) in enumerate(self.COLUMNS):
            if x >= effective_width: break
            attr = self.colors.HEADER
            if i == self.sort_column:
                name += " ↓" if not self.sort_reverse else " ↑"
            safe_addstr(header_y, x, f" {name:<{col_width-1}}"[:col_width], attr)
            x += col_width

        # Dosyaları çiz
        max_rows = height - 5
        visible_files = self.filtered_files[self.scroll_offset : self.scroll_offset + max_rows]
        
        for row_idx, file in enumerate(visible_files):
            abs_row_idx = row_idx + self.scroll_offset
            y = header_y + 1 + row_idx
            x = 0
            
            # Temel satır rengi
            base_attr = curses.A_NORMAL
            if file.selected:
                # Seçili dosyalar için belirgin renk (Cyan arka plan, Siyah yazı)
                base_attr = self.colors.SELECTED 
                if file.modified:
                     # Hem seçili hem modifiye ise farklı bir kombinasyon deneyelim veya bold ekleyelim
                     base_attr |= curses.A_BOLD
            elif file.modified:
                base_attr = self.colors.MODIFIED

            # Satırı temizle (seçiliyse arka plan rengiyle)
            if file.selected:
                 try:
                     self.stdscr.attron(base_attr)
                     self.stdscr.move(y, 0)
                     # Satır sonuna kadar boya
                     self.stdscr.addstr(" " * effective_width)
                     self.stdscr.attroff(base_attr)
                 except curses.error:
                     pass

            for col_idx, (field, name, col_width) in enumerate(self.COLUMNS):
                if x >= effective_width: break
                
                # Durumlar
                is_cursor_row = (abs_row_idx == self.cursor_row)
                is_cursor_col = (col_idx == self.cursor_col)
                is_editing = (self.mode == 'edit')
                
                cell_attr = base_attr
                
                # GÖSTERİLECEK METİN
                if is_editing and is_cursor_col and is_cursor_row:
                    display_val = self.edit_buffer
                else:
                    display_val = file.get_field(field)
                    if field == 'track_num' and not display_val:
                        display_val = "·"

                # HÜCRE STİLİ VE ÇERÇEVE
                prefix = " "
                suffix = " "
                
                if is_cursor_row and is_cursor_col and not getattr(self, 'command_active', False):
                    # AKTİF HÜCRE (KURSÖR)
                    if is_editing:
                        cell_attr = self.colors.EDITING | curses.A_BOLD
                    else:
                        # Normal modda aktif hücre: Ters renk veya özel vurgu
                        # Seçili satırın üzerindeysek zıtlık oluşturmalı
                        if file.selected:
                             # Mavi zemin üzerine beyaz yazı yapıp çerçeveleyelim
                             cell_attr = curses.color_pair(0) | curses.A_REVERSE | curses.A_BOLD
                        else:
                             # Standart aktif hücre
                             cell_attr = curses.A_REVERSE | curses.A_BOLD
                    
                    # Çerçeve efekti
                    prefix = "["
                    suffix = "]"
                
                elif is_cursor_row:
                    # Aktif satır ama aktif sütun değil
                    if not file.selected:
                         cell_attr |= curses.A_BOLD # Sadece bold yap, renk değiştirme
                
                # Başka seçili dosya düzenleniyorsa
                if is_editing and is_cursor_col and file.selected and not is_cursor_row:
                     cell_attr = self.colors.EDITING | curses.A_DIM

                # Metni kırp ve çiz
                # Çerçeve karakterleri için yer ayır
                content_width = col_width - 2 
                trunc_val = display_val[:content_width]
                final_text = f"{prefix}{trunc_val:<{content_width}}{suffix}"
                
                # Eğer sağa sığmıyorsa kes
                if len(final_text) > col_width:
                    final_text = final_text[:col_width]
                
                safe_addstr(y, x, final_text, cell_attr)
                
                # YAZILIMSAL İMLEÇ (Simülasyon)
                if is_editing and is_cursor_col and is_cursor_row:
                    try:
                        cursor_idx = self.edit_cursor_idx
                        content_width = col_width - 2
                        if cursor_idx < content_width:
                            # İmleç karakterini bul
                            char_at_cursor = " "
                            if cursor_idx < len(self.edit_buffer):
                                char_at_cursor = self.edit_buffer[cursor_idx]
                            
                            # İmleci çiz (Prefix '[' karakterinden sonra)
                            cursor_screen_x = x + 1 + cursor_idx
                            if cursor_screen_x < effective_width:
                                self.stdscr.addstr(y, cursor_screen_x, char_at_cursor, 
                                    curses.A_REVERSE | self.colors.EDITING | curses.A_BOLD)
                    except: pass

                x += col_width

        # Status Bar (Footer üstü) - Tam metin gösterimi
        status_y = height - 3
        
        # Önce temizle
        safe_addstr(status_y, 0, " " * (effective_width - 1), self.colors.SECONDARY)
        
        if self.filtered_files and 0 <= self.cursor_row < len(self.filtered_files):
            curr_file = self.filtered_files[self.cursor_row]
            field_name = self.COLUMNS[self.cursor_col][1] # Sütun başlığı
            field_key = self.COLUMNS[self.cursor_col][0]
            
            if self.mode == 'edit' and self.cursor_row == self.cursor_row: # Edit modunda buffer'ı göster
                 full_text = self.edit_buffer
            else:
                 full_text = curr_file.get_field(field_key)
            
            status_text = f" [{field_name}]: {full_text}"
            safe_addstr(status_y, 0, status_text[:effective_width-1], self.colors.SPECIAL | curses.A_BOLD)

        # Footer
        footer_y = height - 2
        if self.message and datetime.now().timestamp() - self.message_time < 3:
            attr = self.colors.ERROR if getattr(self, 'message_is_error', False) else self.colors.SUCCESS
            safe_addstr(footer_y, 0, f" {self.message} "[:width-1], attr | curses.A_REVERSE)
        elif self.mode == 'edit':
            # Düzenleme modu bilgisi
            selected_count = len([f for f in self.filtered_files if f.selected])
            field_name = self.COLUMNS[self.cursor_col][1]
            if selected_count > 0:
                info = f" DÜZENLENİYOR: {selected_count} dosya ({field_name}) | [Enter] Uygula [Esc] İptal"
            else:
                info = f" DÜZENLENİYOR: Mevcut dosya ({field_name}) | [Enter] Uygula [Esc] İptal"
            safe_addstr(footer_y, 0, info[:width-1], self.colors.EDITING | curses.A_REVERSE)
        elif self.filter_query:
            safe_addstr(footer_y, 0, f" Filtre: {self.filter_query}"[:width-1], self.colors.SPECIAL)
        else:
            info = f" Dosya: {self.cursor_row + 1}/{len(self.filtered_files)} | Seçili: {len([f for f in self.files if f.selected])} | Toplam: {len(self.files)}"
            if self.filtered_files:
                current = self.filtered_files[self.cursor_row]
                if current.error:
                    info += f" | HATA: {current.error}"
                elif current.warning:
                    info += f" | {current.warning}"
            else:
                info = " Boş (Filtrelenmiş)"
            safe_addstr(footer_y, 0, info[:width-1], self.colors.SECONDARY)
        
        shortcuts = " [↑↓←→]Hareket [Enter]Düzenle [r]Adlandır [a]OtoNum [s]Sırala [S]Kaydet [i]Bilgi [q]Kapat [/]Ara"
        safe_addstr(height-1, 0, shortcuts, self.colors.SECONDARY)
        
        # Info panel çiz
        if self.info_panel.active and self.filtered_files:
            current_file = self.filtered_files[self.cursor_row]
            self.info_panel.draw(current_file)
            
        # İmleç Konumlandırma (Edit Modu)
        if self.mode == 'edit':
            try:
                curses.curs_set(1)
                # Görünür alanda mı kontrol et
                if self.scroll_offset <= self.cursor_row < self.scroll_offset + max_rows:
                    rel_y = self.cursor_row - self.scroll_offset + header_y + 1
                    
                    # X koordinatını hesapla
                    curr_x = 0
                    for i in range(self.cursor_col):
                        curr_x += self.COLUMNS[i][2]
                    
                    # Hücre genişliği
                    col_width = self.COLUMNS[self.cursor_col][2]
                    
                    # İmleç pozisyonunu sınırla (basit kaydırma yok henüz)
                    content_width = col_width - 2
                    cursor_vis_x = min(self.edit_cursor_idx, content_width - 1)
                    
                    final_x = curr_x + 1 + cursor_vis_x # +1 for '['
                    
                    if final_x < effective_width:
                        self.stdscr.move(rel_y, final_x)
            except:
                pass

    def handle_input(self, key):
        if self.mode == 'edit':
            return self._handle_edit_input(key)
        else:
            return self._handle_navigate_input(key)

    def _handle_edit_input(self, key):
        if key in [10, 13, curses.KEY_ENTER]: # Enter
            field = self.COLUMNS[self.cursor_col][0]
            
            # Seçili dosyaları al, yoksa sadece mevcut dosya
            target_files = [f for f in self.filtered_files if f.selected]
            if not target_files:
                target_files = [self.filtered_files[self.cursor_row]]
            
            # Undo kaydı için önceki değerleri sakla
            undo_changes = []
            for f in target_files:
                undo_changes.append((f, {field: f.get_field(field)}))
            
            # Değişiklikleri uygula ve kaydet
            success_count = 0
            for f in target_files:
                if f.set_field(field, self.edit_buffer):
                    if f.save(): # Otomatik kaydet
                        success_count += 1
                    else:
                        self.show_message(f"Hata: {f.error}", error=True)
            
            # Undo kaydı oluştur
            if success_count > 0:
                undo_manager.push(MetadataAction(f"Düzenleme: {field}={self.edit_buffer}", undo_changes))
                
            if success_count == len(target_files):
                self.show_message(f"{success_count} dosyada '{field}' güncellendi")
            elif success_count > 0:
                self.show_message(f"{success_count}/{len(target_files)} dosya güncellendi", error=True)
            else:
                self.show_message(f"Hata: {field} güncellenemedi", error=True)
            
            self.mode = 'view'
            self.edit_cursor_idx = 0
            curses.curs_set(0)
            return True
        elif key == 27: # ESC
            self.mode = 'view'
            self.edit_cursor_idx = 0
            curses.curs_set(0)
            return True
        elif key == curses.KEY_LEFT:
            if self.edit_cursor_idx > 0:
                self.edit_cursor_idx -= 1
        elif key == curses.KEY_RIGHT:
            if self.edit_cursor_idx < len(self.edit_buffer):
                self.edit_cursor_idx += 1
        elif key == curses.KEY_HOME:
             self.edit_cursor_idx = 0
        elif key == curses.KEY_END:
             self.edit_cursor_idx = len(self.edit_buffer)
        elif key == curses.KEY_BACKSPACE or key == 127 or key == 8: # Backspace
            if self.edit_cursor_idx > 0:
                self.edit_buffer = self.edit_buffer[:self.edit_cursor_idx-1] + self.edit_buffer[self.edit_cursor_idx:]
                self.edit_cursor_idx -= 1
        elif key == curses.KEY_DC: # Delete
             if self.edit_cursor_idx < len(self.edit_buffer):
                 self.edit_buffer = self.edit_buffer[:self.edit_cursor_idx] + self.edit_buffer[self.edit_cursor_idx+1:]
        else:
            try:
                char = chr(key)
                # Kontrol karakteri değilse ve basılabilirse ekle
                if unicodedata.category(char) != 'Cc':
                    self.edit_buffer = self.edit_buffer[:self.edit_cursor_idx] + char + self.edit_buffer[self.edit_cursor_idx:]
                    self.edit_cursor_idx += 1
            except ValueError:
                pass
        return True

    def _handle_navigate_input(self, key):
        height, _ = self.stdscr.getmaxyx()
        max_rows = height - 5

        if key == curses.KEY_UP:
            if self.cursor_row > 0:
                self.cursor_row -= 1
                if self.cursor_row < self.scroll_offset:
                    self.scroll_offset = self.cursor_row
        elif key == curses.KEY_DOWN:
            if self.cursor_row < len(self.filtered_files) - 1:
                self.cursor_row += 1
                if self.cursor_row >= self.scroll_offset + max_rows:
                    self.scroll_offset = self.cursor_row - max_rows + 1
        elif key == curses.KEY_LEFT:
            if self.cursor_col > 0:
                self.cursor_col -= 1
        elif key == curses.KEY_RIGHT:
            if self.cursor_col < len(self.COLUMNS) - 1:
                self.cursor_col += 1
        elif key == ord('m'): # Aşağı taşı
            if self.cursor_row < len(self.filtered_files) - 1:
                idx = self.cursor_row
                f1 = self.filtered_files[idx]
                f2 = self.filtered_files[idx+1]
                
                # Swap in filtered_files
                self.filtered_files[idx], self.filtered_files[idx+1] = self.filtered_files[idx+1], self.filtered_files[idx]
                
                # Swap in files too (if not the same object)
                if self.files is not self.filtered_files:
                    try:
                        i1 = self.files.index(f1)
                        i2 = self.files.index(f2)
                        self.files[i1], self.files[i2] = self.files[i2], self.files[i1]
                    except ValueError:
                        pass
                
                self.cursor_row += 1
                if self.cursor_row >= self.scroll_offset + max_rows:
                    self.scroll_offset = self.cursor_row - max_rows + 1
                self.show_message("Dosya aşağı taşındı")
        elif key == ord('n'): # Yukarı taşı
            if self.cursor_row > 0:
                idx = self.cursor_row
                f1 = self.filtered_files[idx]
                f2 = self.filtered_files[idx-1]
                
                # Swap in filtered_files
                self.filtered_files[idx], self.filtered_files[idx-1] = self.filtered_files[idx-1], self.filtered_files[idx]
                
                # Swap in files too (if not the same object)
                if self.files is not self.filtered_files:
                    try:
                        i1 = self.files.index(f1)
                        i2 = self.files.index(f2)
                        self.files[i1], self.files[i2] = self.files[i2], self.files[i1]
                    except ValueError:
                        pass
                
                self.cursor_row -= 1
                if self.cursor_row < self.scroll_offset:
                    self.scroll_offset = self.cursor_row
                self.show_message("Dosya yukarı taşındı")
        elif key == ord(' '): # Boşluk: Seçim
            if self.filtered_files:
                f = self.filtered_files[self.cursor_row]
                f.selected = not f.selected
                # Shift seçimi için (basit hali)
                self._last_selected_row = self.cursor_row
        elif key == ord('S'): # Büyük S: Kaydet
            count = 0
            errors = 0
            total_modified = 0
            for f in self.files:
                if f.modified:
                    total_modified += 1
                    if f.save():
                        count += 1
                    else:
                        errors += 1
            
            if total_modified == 0:
                self.show_message("Kaydedilecek değişiklik yok (Enter ile otomatik kaydediliyor)")
            elif errors > 0:
                self.show_message(f"{count} kaydedildi, {errors} hata oluştu!", error=True)
            else:
                self.show_message(f"{count} dosya kaydedildi")
        elif key == ord('a'): # Tümünü Seç / Kaldır
            if self.filtered_files:
                # Eğer hepsi seçiliyse kaldır, değilse hepsini seç
                all_selected = all(f.selected for f in self.filtered_files)
                new_state = not all_selected
                for f in self.filtered_files:
                    f.selected = new_state
                
                count = len(self.filtered_files) if new_state else 0
                self.show_message(f"{count} dosya seçildi")
        elif key == ord('A'): # Otomatik Numaralandır
            # Sadece seçili dosyaları (veya tümünü) numaralandır
            target_files = [f for f in self.filtered_files if f.selected]
            if not target_files:
                target_files = self.filtered_files
            
            # Sıralamaya göre numaralandır
            for i, f in enumerate(target_files, 1):
                f.set_field('track_num', str(i))
                f.save() # Hemen kaydet
            
            self.show_message(f"{len(target_files)} dosya numaralandırıldı")
        elif key in [10, 13, curses.KEY_ENTER]: # Enter: Düzenle
            if self.filtered_files:
                self.mode = 'edit'
                field = self.COLUMNS[self.cursor_col][0]
                
                # Seçili dosyaları kontrol et
                selected_files = [f for f in self.filtered_files if f.selected]
                if selected_files:
                    # Seçili dosyalarda ortak değer var mı kontrol et
                    values = set(f.get_field(field) for f in selected_files)
                    if len(values) == 1:
                        # Hepsi aynı değere sahip
                        self.edit_buffer = values.pop()
                    else:
                        # Farklı değerler var, boş başlat
                        self.edit_buffer = ""
                        self.show_message(f"{len(selected_files)} dosya seçili (farklı değerler)")
                else:
                    # Seçili dosya yok, sadece mevcut dosya
                    self.edit_buffer = self.filtered_files[self.cursor_row].get_field(field)
                
                self.edit_cursor_idx = len(self.edit_buffer)
                curses.curs_set(1)
        elif key == ord('a'): # a: Oto numaralandır
            self.auto_number_tracks()
        elif key == ord('s'): # s: Sırala
            self.sort_by_column()
        elif key == ord('r'):
            return 'rename_shortcut'
        elif key == ord(':'):
            return 'command'
        elif key == ord('?'):
            self.show_help()
        elif key == ord('q'):
            return 'quit'
        elif key == ord('/'):
            return 'search'
        elif key == 5: # Ctrl+E: Meta Editor (SuperID3Editor'a bırak)
            return 'meta_editor'
        elif key == 1: # Ctrl+A: Tümünü seç
            all_selected = all(f.selected for f in self.filtered_files)
            for f in self.filtered_files:
                f.selected = not all_selected
            self.show_message(f"{'Tümü seçildi' if not all_selected else 'Seçim kaldırıldı'}")
        
        return True

    def auto_number_tracks(self):
        """Seçili veya tüm dosyaları mevcut sıraya göre numaralandırır."""
        target_files = [f for f in self.filtered_files if f.selected]
        if not target_files:
            target_files = self.filtered_files
        
        # Undo kaydı
        undo_changes = []
        for f in target_files:
            undo_changes.append((f, {'track_num': f.get_field('track_num')}))
        undo_manager.push(MetadataAction("Otomatik Numaralandırma", undo_changes))

        for i, f in enumerate(target_files, 1):
            f.set_field('track_num', f"{i}/{len(target_files)}")
        
        self.show_message(f"{len(target_files)} dosya numaralandırıldı")

    def sort_by_column(self):
        """Geçerli sütuna göre sıralar."""
        field = self.COLUMNS[self.cursor_col][0]
        
        if self.sort_column == self.cursor_col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = self.cursor_col
            # Track num için varsayılan yükselen, diğerleri için alfabetik
            self.sort_reverse = False
        
        def sort_key(f):
            val = f.get_field(field)
            if field == 'track_num':
                # Nümerik sıralama yap (1, 2, 10 şeklinde)
                try:
                    # 1/12 formatını temizle
                    num_str = val.split('/')[0] if '/' in val else val
                    return int(num_str) if num_str else 0
                except:
                    return 0
            return val.lower()

        self.filtered_files.sort(key=sort_key, reverse=self.sort_reverse)
        # self.files'ı da aynı sıraya getir (opsiyonel ama beklenen davranış olabilir)
        # filtered_files != files ise senkronize et
        if self.files is not self.filtered_files:
             # Burada karmaşık bir senkronizasyon gerekebilir, şimdilik filtered_files yeterli
             pass
             
        self.show_message(f"Sıralandı: {self.COLUMNS[self.cursor_col][1]}")

    def apply_filter(self, query: str):
        self.filter_query = query
        if not query:
            self.filtered_files = list(self.files)
            self.cursor_row = 0
            self.scroll_offset = 0
            return

        parts = query.lower().split()
        results = list(self.files)

        field_map = {
            'track': 'track_num',
            'no': 'track_num',
            'artist': 'artist',
            'sanatçı': 'artist',
            'album': 'album',
            'albüm': 'album',
            'title': 'title',
            'başlık': 'title',
            'year': 'year',
            'yıl': 'year',
            'genre': 'genre',
            'tür': 'genre'
        }

        for part in parts:
            if ':' in part:
                key, val = part.split(':', 1)
                internal_key = field_map.get(key.strip(), key.strip())
                if val.strip():
                    results = [f for f in results if val.strip() in f.get_field(internal_key).lower()]
            else:
                results = [
                    f for f in results 
                    if part in f.filename.lower() or 
                       any(part in f.get_field(col[0]).lower() for col in self.COLUMNS)
                ]
        
        self.filtered_files = results
        self.cursor_row = 0
        self.scroll_offset = 0

    def show_help(self):
        # Basit bir pop-up mesajı
        help_msg = "Yardım: [↑↓←→] Gezinme, [Space] Seçim, [Enter] Düzenleme, [a] Oto-No, [s] Sırala, [S] Kaydet, [q] Geri, [:] Komut"
        self.show_message(help_msg)
