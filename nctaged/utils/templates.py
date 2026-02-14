from typing import List, Tuple

class RenameTemplates:
    TEMPLATES = {
        'default': '%track%.%title% - %artist%',
        'minimal': '%artist% - %title%',
        'album': '%track% - %title% [%album%]',
        'full': '%track% - %artist% - %title% (%year%) [%genre%]',
        'compact': '%artist% - %track% - %title%',
        'date_first': '%year% - %artist% - %album% - %track% - %title%',
        'flac_style': '%artist% - %year% - %album% - %track% - %title%',
        'kodi': '%artist%/%album%/%track% - %title%',
        'plex': '%artist% - %album%/%track% %title%',
    }

    @classmethod
    def get_template(cls, name: str) -> str:
        return cls.TEMPLATES.get(name, cls.TEMPLATES['default'])

    @classmethod
    def list_templates(cls) -> List[Tuple[str, str]]:
        return [(k, v) for k, v in cls.TEMPLATES.items()]

    @classmethod
    def add_custom(cls, name: str, pattern: str):
        cls.TEMPLATES[name] = pattern

    @classmethod
    def preview(cls, pattern: str, music_file) -> str:
        return music_file.apply_pattern(pattern) if music_file else "N/A"

    @classmethod
    def get_help_text(cls) -> str:
        """Yeniden adlandırma şablonları için yardım metni."""
        help_text = """
Yeniden Adlandırma Şablonları:
%artist% - Sanatçı adı
%title% - Parça başlığı
%album% - Albüm adı
%album_artist% - Albüm sanatçısı
%track% - Parça numarası (iki haneli: 01, 02)
%track_raw% - Parça numarası (tek haneli: 1, 2)
%year% - Yıl (ilk 4 karakter)
%genre% - Tür
%composer% - Besteci
%publisher% - Yayıncı
%disc% - Disk numarası (iki haneli)
%filename% - Dosya adı (uzantı hariç)
%ext% - Dosya uzantısı (.mp3 gibi)

Örnek: %artist% - %track% - %title%
Sonuç: Led Zeppelin - 04 - Black Dog.mp3
        """
        return help_text.strip()
