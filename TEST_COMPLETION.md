# Komut Tamamlama Sistemi Test Rehberi

## Özellikler

### 1. Tab Komut Tamamlama
- Komut modunda (`:` ile başlayan) Tab tuşu ile komutları tamamlayın
- Birden fazla eşleşme varsa Tab'a tekrar basarak diğer seçeneklere geçin
- Öneriler ekranın alt kısmında gösterilir

### 2. Akıllı Bilgi Paneli
- Ekran genişliği > 100 karakter ise otomatik açılır
- `i` tuşu ile manuel açıp kapatabilirsiniz
- Teknik bilgiler ve cover art gösterir

### 3. Geliştirilmiş Cover Gösterimi
- Daha güzel ASCII art
- Yerel cover önerileri
- Format bilgisi

## Test Senaryoları

### Senaryo 1: Komut Tamamlama
1. Uygulamayı başlatın: `python3 run.py`
2. `:` tuşuna basarak komut moduna geçin
3. `r` yazın ve Tab'a basın
   - Beklenen: `ren` veya `rename` tamamlanır
   - Tab'a tekrar basın: Diğer seçeneğe geçer
4. Backspace ile silerek `q` yazın ve Tab'a basın
   - Beklenen: `q`, `q!`, `quit` arasında geçiş
5. `au` yazın ve Tab'a basın
   - Beklenen: `auto`, `autonumber`, `autocover` arasında geçiş

### Senaryo 2: Bilgi Paneli
1. Bir MP3 klasörüne gidin
2. Enter ile tablo moduna geçin
3. Ekran genişliği yeterliyse bilgi paneli otomatik açık olmalı
4. `i` tuşu ile paneli kapatıp açın
5. Cover bilgilerini ve teknik detayları kontrol edin

### Senaryo 3: Cover Gösterimi
1. Tablo modunda bir MP3 seçin
2. Bilgi panelini açın (`i`)
3. Cover varsa güzel ASCII art gösterilmeli
4. Cover yoksa yerel dosya önerisi gösterilmeli

## Komut Listesi
Tamamlanabilir komutlar:
- w, wq, q, q!, quit
- cd, sort, auto, autonumber
- ren, rename, tag
- play, help, h
- cover, autocover

## Kısayollar
- `:` - Komut modu
- Tab - Komut tamamlama
- `i` - Bilgi paneli aç/kapat
- `q` - Çıkış
- `r` - Rename kısayolu
