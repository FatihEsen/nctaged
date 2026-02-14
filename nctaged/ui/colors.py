import curses

class Colors:
    def setup(self):
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)
        curses.init_pair(2, curses.COLOR_GREEN, -1)
        curses.init_pair(3, curses.COLOR_YELLOW, -1)
        curses.init_pair(4, curses.COLOR_RED, -1)
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)
        curses.init_pair(6, curses.COLOR_BLUE, -1)
        curses.init_pair(7, curses.COLOR_BLACK, curses.COLOR_CYAN)  # SELECTED için
        curses.init_pair(8, curses.COLOR_BLACK, curses.COLOR_YELLOW) # EDITING için (siyah yazı, sarı arka plan)
        curses.init_pair(9, curses.COLOR_GREEN, curses.COLOR_BLACK)
        curses.init_pair(10, curses.COLOR_WHITE, curses.COLOR_RED)
        self.HEADER = curses.color_pair(1) | curses.A_BOLD
        self.SUCCESS = curses.color_pair(2)
        self.WARNING = curses.color_pair(3)
        self.ERROR = curses.color_pair(4) | curses.A_BOLD
        self.SPECIAL = curses.color_pair(5)
        self.SECONDARY = curses.color_pair(6)
        self.SELECTED = curses.color_pair(7) # Artık siyah/yazı cyan/arka
        self.EDITING = curses.color_pair(8) # Artık siyah/yazı sarı/arka
        self.MODIFIED = curses.color_pair(9)
        self.ERROR_BG = curses.color_pair(10)
