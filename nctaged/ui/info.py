import curses
from typing import Optional
from nctaged.core.music import MusicFile
from nctaged.ui.colors import Colors

class InfoPanel:
    def __init__(self, stdscr, colors: Colors):
        self.stdscr = stdscr
        self.colors = colors
        self.width = 30
        self.active = False

    def draw(self, music_file: Optional[MusicFile]):
        if not self.active:
            return

        height, width = self.stdscr.getmaxyx()
        start_x = width - self.width
        
        # Panel çerçevesi çiz
        for y in range(1, height - 2):
            try:
                self.stdscr.addstr(y, start_x, "│", self.colors.SECONDARY)
            except curses.error:
                pass

        if not music_file:
            return

        def safe_addstr(y, x, text, attr=curses.A_NORMAL):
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

        # Başlıklar ve içerik
        curr_y = 2
        safe_addstr(curr_y, start_x + 2, "TEKNİK BİLGİLER", self.colors.HEADER)
        curr_y += 2
        
        tech = music_file.get_technical_info()
        details = [
            ("Süre", tech['duration']),
            ("Bitrate", tech['bitrate']),
            ("Örnekleme", tech['sample_rate']),
            ("Kanal", tech['mode']),
            ("Boyut", tech['size']),
        ]

        for label, val in details:
            safe_addstr(curr_y, start_x + 2, f"{label}:", self.colors.SECONDARY)
            safe_addstr(curr_y, start_x + 12, str(val), curses.A_BOLD)
            curr_y += 1

        curr_y += 1
        safe_addstr(curr_y, start_x + 2, "ALBÜM KAPAĞI", self.colors.HEADER)
        curr_y += 2

        covers = music_file.get_cover_info()
        if not covers:
            safe_addstr(curr_y, start_x + 2, "Gömülü kapak yok", self.colors.WARNING)
            curr_y += 2
            # Yerel kapak arama önerisi
            local_cover = music_file.find_local_cover()
            if local_cover:
                safe_addstr(curr_y, start_x + 2, f"Yerel: {local_cover.name[:15]}", self.colors.SUCCESS | curses.A_DIM)
                curr_y += 1
        else:
            # Daha güzel bir albüm kapağı göstergesi
            safe_addstr(curr_y, start_x + 2, "     ╔═══════════╗", self.colors.SUCCESS)
            safe_addstr(curr_y+1, start_x + 2, "     ║  ♫ COVER  ║", self.colors.SUCCESS | curses.A_BOLD)
            safe_addstr(curr_y+2, start_x + 2, "     ║    ART    ║", self.colors.SUCCESS | curses.A_BOLD)
            safe_addstr(curr_y+3, start_x + 2, "     ║  ♪ IMAGE  ║", self.colors.SUCCESS | curses.A_BOLD)
            safe_addstr(curr_y+4, start_x + 2, "     ╚═══════════╝", self.colors.SUCCESS)
            curr_y += 6

            for i, c in enumerate(covers):
                safe_addstr(curr_y, start_x + 2, f"Format: {c['mime'].split('/')[-1].upper()}", self.colors.SECONDARY)
                safe_addstr(curr_y + 1, start_x + 2, f"Boyut: {c['size']}", self.colors.SECONDARY)
                curr_y += 3
                if i >= 0:  # Sadece ilk kapağı göster
                    break

        # Alt kısım
        safe_addstr(height-3, start_x + 2, "[i] Paneli Kapat", self.colors.SECONDARY | curses.A_DIM)

