# AuraLyrics

**v5.3 Pro**

[English](README.md) · [Türkçe](README.tr.md)

Windows 10 / 11 için ücretsiz ve açık kaynaklı **senkronize masaüstü şarkı sözü** ve **ritme duyarlı ekran kenarı ambiyans ışığı** uygulaması. Spotify, Apple Music ve Windows medya kontrollerinde (SMTC) görünen tüm oynatıcılarla çalışır.

## Özellikler

- **16 Animasyonlu Şarkı Sözü Stili:** `Wall`, `Butter`, `Native Design`, `Codestyle`, `Fisheye`, `Constellation`, `Silk`, `Slot Machine`, `Record`, `Web`, `Ship`, `Visual`, `Fisheye Visual`, `Codestyle Visual`, `Branches`, `Magnetic Rose`.
- **Serbest Konumlandırma:** **Ekranda Sürükle** modu, X/Y sürgüleri veya hızlı hizalama butonlarıyla (Üst, Orta, Alt, Sol Alt, Sağ Alt) ekranın istediğin noktasına yerleştir.
- **Ambiyans Kenar Işığı:** Albüm kapağı rengine otomatik uyum sağlar veya 2 özel renk (gradient), kalınlık (20–160 px) ve parlaklık ayarı sunar.
- **Canlı Ritim Senkronu:** `soundcard` + `numpy` ile Windows WASAPI loopback üzerinden sistem sesine tepki verir (mikrofon kullanmaz).
- **Tıklama Geçiren Katman:** Oyun oynarken veya çalışırken arkadaki pencerelere kesintisiz tıklayabilirsin.
- **Akıllı Senkron:** `[offset:ms]` LRC etiketlerini okur, her şarkı için ayrı senkron değerini `auralyrics_settings.json` içinde saklar.

- **Görünüm ve Dil:** 21 yazı fontundan birini seçebilir, uygulama içinde Türkçe ve İngilizce arasında geçiş yapabilir ve menü tema renklerini özelleştirebilirsin. Tek bir rengi tüm tema öğelerine uygulayabilir veya şarkı sözü rengini bağımsız ayarlayabilirsin.
- **Akıcı Animasyonlar:** Delta-time animasyonları farklı kare hızlarında tutarlı hareket sağlar.

## Kurulum

```bash
git clone https://github.com/polatyusuftahayusuf-lab/AuraLyrics.git
cd AuraLyrics
pip install -r requirements.txt
python verci_lyrics.py
```

## Tek Tıkla `.exe` Oluşturma

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name "AuraLyrics" verci_lyrics.py
```

Çıktı dosyası `dist/AuraLyrics.exe` altında oluşur.

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında açık kaynak olarak sunulmaktadır.
