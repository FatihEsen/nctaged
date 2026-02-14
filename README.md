# nctaged (SuperID3Editor)

**nctaged**, Python ile yazılmış güçlü, vim-benzeri terminal tabanlı bir MP3 etiket düzenleyicisidir. Terminalinizin rahatlığında verimli toplu ID3 etiket düzenleme, dosya yeniden adlandırma ve kapak resmi yönetimi yapmanızı sağlar.

## Özellikler

- **TUI Arayüzü**: `curses` kullanan hızlı ve hafif terminal kullanıcı arayüzü.
- **Vim-benzeri Komutlar**: Sekme tamamlama özellikli tanıdık komut satırı arayüzü (`:w`, `:q`, `:tag`, vb.).
- **Meta Veri Düzenleme**: Standart ID3v2.3/v2.4 etiketleri için destek (Başlık, Sanatçı, Albüm, Yıl, Tür, vb.).
- **Kapak Resmi Yönetimi**:
    - Bilgi Panelinde kapak resmi detaylarını görüntüleme.
    - Resim dosyalarından kapak resmi ekleme/değiştirme.
    - Klasördeki kapak resmini otomatik bulmak için `:autocover` komutu.
- **Toplu Yeniden Adlandırma**: Özelleştirilebilir şablonlar kullanarak dosyaları etiketlerine göre yeniden adlandırma.
- **Geri Alma Sistemi**: Meta veri, yeniden adlandırma ve kapak resmi değişikliklerini güvenle geri alma.
- **3 Sütunlu Gezgin**: `lf` veya `ranger` tarzı (Ebeveyn, Mevcut, Önizleme) gezinme moduna geçildi.
- **Akıllı Bilgi Paneli**: Teknik detayları (bit hızı, süre, vb.) ve kapak resmi durumunu görüntüler.

## Ekran Görüntüleri

![Ana Ekran](screenshot/20260214_174047.png)
![Komut Modu](screenshot/20260214_174107.png)

## Gereksinimler

- Python 3.6+
- `mutagen` kütüphanesi (meta veri işleme için)

## Kurulum

1.  Depoyu klonlayın:
    ```bash
    git clone https://github.com/yourusername/nctaged.git
    cd nctaged
    ```

2.  Python bağımlılıklarını yükleyin:
    ```bash
    pip install mutagen
    ```

## Kullanım

Uygulamayı çalıştırın:

```bash
python3 run.py
```

### Tuş Atamaları

- **Gezinme**: `Yön Tuşları` veya `h` `j` `k` `l`
- **Alanı Düzenle**: `Enter`
- **Komut Modu**: `:`
- **Arama/Filtreleme**: `/`
- **Bilgi Panelini Aç/Kapat**: `i`
- **Seçim**: `Boşluk` (seçimi değiştir), `v` (seçimi tersine çevir), `V` (tümünü seç)

### Komutlar

`:` ile komut moduna girin ve yazın:

| Komut | Açıklama |
| :--- | :--- |
| `:w` | Değişiklikleri kaydedilen dosyalara uygula. |
| `:q` / `:quit` | Uygulamadan çık. |
| `:wq` | Kaydet ve çık. |
| `:cd <yol>` | Dizin değiştir. |
| `:tag <alan> <değer>` | Seçili dosyalar için toplu etiket ayarla (örn: `:tag artist Queen`). |
| `:ren` / `:rename` | Dosyaları etiketlere göre yeniden adlandır. Argümansız kullanımda interaktif menü açar. |
| `:cover <resim>` | Seçili dosyalar için kapak resmi ayarla. |
| `:autocover` | Otomatik olarak `cover.jpg`, `folder.jpg`, vb. ara ve uygula. |
| `:auto` / `:autonumber` | Sıralamaya göre parçaları otomatik numaralandır. |
| `:help` | Yardımı göster. |

### Yeniden Adlandırma Şablonları

`:rename` kullanırken şu yer tutucuları kullanabilirsiniz:

- `%track%` - Parça numarası
- `%title%` - Şarkı başlığı
- `%artist%` - Sanatçı adı
- `%album%` - Albüm adı
- `%year%` - Yıl

Örnek: `:rename %track% - %title%`

## Lisans

MIT Lisansı.
