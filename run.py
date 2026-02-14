#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import curses
import locale
import sys
from nctaged.ui.editor import SuperID3Editor
locale.setlocale(locale.LC_ALL, '')

def main():
    try:
        curses.wrapper(lambda stdscr: SuperID3Editor(stdscr).run())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Kritik Hata: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
