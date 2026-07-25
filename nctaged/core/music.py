import re
import shutil
import os
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any
try:
    from mutagen.mp3 import MP3
    from mutagen.id3 import ID3, TIT2, TPE1, TALB, TPE2, TCON, TRCK, TDRC, TYER, APIC, COMM, USLT, TPOS
    import mutagen.id3
except ImportError:
    pass

class MusicFile:
    FILENAME_PATTERNS = [
        (r'^(\d+)\s*-\s*(.*?)\s*-\s*(.*?)(?:\.mp3)?$', ['track_num', 'artist', 'title']),
        (r'^(.*?)\s*-\s*(.*?)\s*-\s*(\d+)\s*-\s*(.*?)(?:\.mp3)?$', ['artist', 'album', 'track_num', 'title']),
        (r'^(.*?)\s*-\s*(.*?)(?:\.mp3)?$', ['artist', 'title']),
        (r'^(\d+)\.\s*(.*?)\s*-\s*(.*?)(?:\.mp3)?$', ['track_num', 'title', 'artist']),
        (r'^(.*?)\s*-\s*(.*?)(?:\.mp3)?$', ['title', 'artist']),
        (r'^(\d+)[_\s]+(.*?)-(.*)\.mp3$', ['track_num', 'title', 'artist']),
        (r'^(\d+)\.(.*?)\.(.*)\.mp3$', ['track_num', 'title', 'artist']),
    ]

    def __init__(self, path: str):
        self.path = Path(path).resolve()
        self.filename = self.path.name
        self.selected = False
        self.modified = False
        self.audio = None
        self.error = None
        self.warning = None
        self._original_values = {}
        self._original_values = {}
        self._load()

    def update_path(self, new_path: Path):
        """Dosya yolu değiştiğinde çağrılır (rename sonrası)."""
        self.path = new_path.resolve()
        self.filename = self.path.name
        # Mutagen nesnesini yeniden yüklemeye gerek yok, sadece kaydederken path'i biliyor mu?
        # Mutagen MP3 nesnesi path'i 'filename' attribute'unda tutar.
        if self.audio:
            self.audio.filename = str(self.path)

    def _load(self):
        try:
            # Mutagen ile yükle
            try:
                self.audio = MP3(str(self.path), ID3=ID3)
            except mutagen.id3.ID3NoHeaderError:
                # ID3 tag yoksa oluştur
                self.audio = MP3(str(self.path))
                self.audio.add_tags()
            
            # ID3 tagler yüklendi mi kontrol et
            if not self.audio.tags:
                self.audio.add_tags()
                
        except Exception as e:
            self.audio = None
            self.error = str(e)

    def get_field(self, field: str) -> str:
        if not self.audio or not self.audio.tags:
            return ""
        
        tags = self.audio.tags
        try:
            if field == 'title':
                return str(tags.get('TIT2', ''))
            elif field == 'artist':
                return str(tags.get('TPE1', ''))
            elif field == 'album':
                return str(tags.get('TALB', ''))
            elif field == 'album_artist':
                return str(tags.get('TPE2', ''))
            elif field == 'year':
                # TDRC (v2.4) veya TYER (v2.3)
                val = tags.get('TDRC') or tags.get('TYER')
                return str(val[0]) if val else ""
            elif field == 'genre':
                return str(tags.get('TCON', ''))
            elif field == 'track_num':
                return str(tags.get('TRCK', ''))
            elif field == 'disc_num':
                return str(tags.get('TPOS', ''))
            elif field == 'comments':
                # COMM
                val = tags.get('COMM::eng') or tags.get('COMM:')
                return str(val) if val else ""
            elif field == 'lyrics':
                # USLT
                val = tags.get('USLT::eng') or tags.get('USLT:')
                return str(val) if val else ""
            elif field == 'bit_rate':
                return str(int(self.audio.info.bitrate / 1000)) + " kbps" if self.audio and self.audio.info else ""
            elif field == 'sample_rate':
                return str(self.audio.info.sample_rate) + " Hz" if self.audio and self.audio.info else ""
            elif field == 'duration':
                secs = int(self.audio.info.length)
                return f"{secs // 60:02d}:{secs % 60:02d}"
            elif field == 'file_size':
                return str(self.path.stat().st_size)
            elif field == 'mode':
                 # Mutagen mode bilgisini string olarak vermez, kanalı sayar
                 return "Stereo" if self.audio.info.channels == 2 else "Mono"
            return ""
        except:
            return ""

    def get_track_number(self) -> Optional[int]:
        val = self.get_field('track_num')
        if not val: return None
        try:
            if '/' in val:
                return int(val.split('/')[0])
            return int(val)
        except:
            return None

    def set_field(self, field: str, value: str, track_auto: bool = False) -> bool:
        if not self.audio: return False
        
        if field not in self._original_values:
            self._original_values[field] = self.get_field(field)
            
        tags = self.audio.tags
        try:
            val = str(value).strip()
            if not val:
                # Değer boşsa tag'i silmeyi dene
                # Frame map
                frame_map = {
                    'title': 'TIT2', 'artist': 'TPE1', 'album': 'TALB',
                    'album_artist': 'TPE2', 'genre': 'TCON', 'track_num': 'TRCK',
                    'year': 'TDRC', 'disc_num': 'TPOS' 
                    # COMM ve USLT özel işlem gerektirir
                }
                
                fid = frame_map.get(field)
                if fid and fid in tags:
                    del tags[fid]
                
                if field == 'year':
                     if 'TYER' in tags: del tags['TYER']
                     
                self.modified = True
                return True

            # Değer atama
            if field == 'title':
                tags.add(TIT2(encoding=3, text=val))
            elif field == 'artist':
                tags.add(TPE1(encoding=3, text=val))
            elif field == 'album':
                tags.add(TALB(encoding=3, text=val))
            elif field == 'album_artist':
                tags.add(TPE2(encoding=3, text=val))
            elif field == 'year':
                # TDRC kullan (Standart)
                tags.add(TDRC(encoding=3, text=val))
                # TYER (v2.3 uyumluluğu için, Mutagen otomatik halledebiliyor ama manuel ekleyelim)
                tags.add(TYER(encoding=3, text=val))
            elif field == 'genre':
                tags.add(TCON(encoding=3, text=val))
            elif field == 'track_num':
                tags.add(TRCK(encoding=3, text=val))
            elif field == 'disc_num':
                tags.add(TPOS(encoding=3, text=val))
            elif field == 'comments':
                tags.add(COMM(encoding=3, lang='eng', desc='', text=val))
            elif field == 'lyrics':
                tags.add(USLT(encoding=3, lang='eng', desc='', text=val))
            
            self.modified = True
            return True
        except Exception as e:
            self.error = str(e)
            return False

    def save(self) -> bool:
        if self.audio:
            # Gömülü kapak resmi yoksa klasördeki standart kapağı otomatik bul ve ekle
            if not self.get_cover_data():
                local_cover = self.find_local_cover()
                if local_cover:
                    self.set_cover(str(local_cover))

            if self.modified:
                try:
                    # v2.3 olarak kaydetmek daha uyumlu olabilir
                    self.audio.save(v2_version=3)
                    self.modified = False
                    self._original_values = {}
                    self.error = None
                    return True
                except Exception as e:
                    self.error = str(e)
                    return False
        return True

    def set_cover(self, image_path: str) -> bool:
        if not self.audio: return False
        try:
            path = Path(image_path)
            if not path.exists(): return False
            
            mime = 'image/jpeg'
            if path.suffix.lower() == '.png':
                mime = 'image/png'
                
            with open(path, 'rb') as f:
                img_data = f.read()
                
            self.audio.tags.add(
                APIC(
                    encoding=3, # 3=utf-8
                    mime=mime,
                    type=3, # 3=front cover
                    desc=u'Front Cover',
                    data=img_data
                )
            )
            self.modified = True
            return True
        except Exception as e:
            self.error = str(e)
            return False

    def set_cover_from_data(self, data: bytes, mime: str) -> bool:
        if not self.audio: return False
        try:
            # APIC frame oluştur/güncelle
            self.audio.tags.add(
                APIC(
                    encoding=3, # 3=utf-8
                    mime=mime,
                    type=3, # 3=front cover
                    desc=u'Front Cover',
                    data=data
                )
            )
            self.modified = True
            return True
        except Exception as e:
            self.error = str(e)
            return False

            return False

    def apply_pattern(self, pattern: str) -> str:
        """Dosya adını şablona göre oluşturur."""
        # Basit yer tutucu değişimi
        filename = pattern
        
        track_raw = self.get_field('track_num') or '0'
        track_padded = '00'
        if track_raw:
            # 1/10 formatını temizle
            clean_track = track_raw.split('/')[0]
            try:
                # Sayıya çevir ve 2 haneli yap (veya daha fazla gerekirse)
                track_padded = str(int(clean_track)).zfill(2)
            except:
                track_padded = clean_track.zfill(2)

        # Olası yer tutucular
        placeholders = {
            '%artist%': self.get_field('artist') or 'Unknown Artist',
            '%title%': self.get_field('title') or 'Unknown Title',
            '%album%': self.get_field('album') or 'Unknown Album',
            '%album_artist%': self.get_field('album_artist') or 'Unknown Artist',
            '%year%': self.get_field('year') or '',
            '%genre%': self.get_field('genre') or '',
            '%track%': track_padded,
            '%track_raw%': track_raw.split('/')[0],
            '%disc%': (self.get_field('disc_num') or '1').split('/')[0].zfill(1),
            '%composer%': self.get_field('composer') or '',
            '%filename%': self.path.stem,
            '%ext%': self.path.suffix,
        }
        
        for key, value in placeholders.items():
            if key in filename:
                filename = filename.replace(key, str(value))
        
        # Uzantıyı ekle (eğer şablonda yoksa)
        if not filename.lower().endswith('.mp3'):
            filename += '.mp3'
            
        return self._sanitize_filename(filename)

    def _sanitize_filename(self, filename: str) -> str:
        """Dosya adındaki geçersiz karakterleri temizler."""
        # Linux için sadece / ve null byte yasaktır ama daha güvenli olması için
        # yaygın geçersiz karakterleri _ ile değiştirelim
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        return filename.strip()

    def remove_cover(self) -> bool:
        if not self.audio or not self.audio.tags: return False
        try:
            # Tüm APIC taglerini sil
            keys_to_remove = [k for k in self.audio.tags.keys() if k.startswith('APIC')]
            for k in keys_to_remove:
                del self.audio.tags[k]
            
            if keys_to_remove:
                self.modified = True
                return True
            return False
        except Exception as e:
            self.error = str(e)
            return False

    def get_cover_data(self) -> Optional[bytes]:
        if not self.audio or not self.audio.tags: return None
        # APIC frame ara
        for key in self.audio.tags.keys():
            if key.startswith('APIC'):
                return self.audio.tags[key].data
        return None

    def find_local_cover(self) -> Optional[Path]:
        folder = self.path.parent
        if not folder.exists():
            return None

        patterns = [
            'folder', 'cover', 'albumart', 'albumartsmall', 
            'album', 'front', 'art', 'coverart', 'folderart'
        ]
        extensions = ['.jpg', '.jpeg', '.png']

        try:
            folder_entries = list(folder.iterdir())
            # 1. Öncelikli standart isimleri kontrol et (Büyük/küçük harf duyarsız)
            for pat in patterns:
                for ext in extensions:
                    target_name = f"{pat}{ext}".lower()
                    for f in folder_entries:
                        if f.is_file() and f.name.lower() == target_name:
                            return f

            # 2. Herhangi bir resim dosyası
            for f in folder_entries:
                if f.is_file() and f.suffix.lower() in extensions:
                    return f
        except Exception:
            pass

        return None

    def get_technical_info(self) -> Dict[str, Any]:
        info = { 'bitrate': 'N/A', 'sample_rate': 'N/A', 'duration': '00:00', 'size': '0.0 MB', 'mode': 'N/A' }
        if self.audio and self.audio.info:
            info['bitrate'] = f"{int(self.audio.info.bitrate / 1000)} kbps"
            info['sample_rate'] = f"{self.audio.info.sample_rate} Hz"
            secs = int(self.audio.info.length)
            info['duration'] = f"{secs // 60:02d}:{secs % 60:02d}"
            info['mode'] = "Stereo" if self.audio.info.channels == 2 else "Mono"
            
        info['size'] = f"{self.path.stat().st_size / (1024*1024):.2f} MB"
        return info

    def get_cover_info(self) -> List[Dict[str, Any]]:
        covers = []
        if self.audio and self.audio.tags:
            for key in self.audio.tags.keys():
                if key.startswith('APIC'):
                    apic = self.audio.tags[key]
                    covers.append({
                        'type': 3, # Front Cover varsayalım
                        'mime': apic.mime,
                        'size': f"{len(apic.data) / 1024:.1f} KB",
                        'desc': apic.desc
                    })
        return covers


