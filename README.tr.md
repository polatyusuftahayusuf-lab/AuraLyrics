# AuraLyrics v9.0 Ultimate

[English](README.md) · [Türkçe](README.tr.md)

AuraLyrics, senkronize şarkı sözleri, animasyonlu sahneler ve ritme duyarlı ambiyans ışığı sunan bir Windows masaüstü uygulamasıdır.

## Özellikler

- Çalan parçayı Windows SMTC üzerinden okur.
- Senkronize sözleri LRCLIB üzerinden alır, gerektiğinde NetEase kaynağına başvurur.
- Animasyonlu söz stilleri, albüm ve saydam katman modları, yazı tipi ve parlama ayarları sunar.
- Ses senkronizasyonu kullanılabildiğinde WASAPI loopback ile sistem sesine tepki verir.
- Ekran seçimini, tıklama geçiren katmanı ve ayarların saklanmasını destekler. `Ctrl+Shift+O` ile tıklama geçişini açıp kapatabilirsin.
- Mevcutsa v8 ve v7 ayarlarını taşır.

## Gereksinimler

Windows 10 veya 11 ve Python 3.10 veya üzeri önerilir. Gömülü tarayıcı arayüzü için WebView2 çalışma zamanı gerekir. Söz arama ve harici yazı tipleri için internet bağlantısı gerekir.

## Kurulum ve çalıştırma

```powershell
git clone https://github.com/polatyusuftahayusuf-lab/AuraLyrics.git
cd AuraLyrics
python -m pip install -r requirements.txt
python auralyrics_v9.py
```

Sözleri görüntülemek için uyumlu bir medya oynatıcıda parça çal. Kullanılabilirlik, oynatıcının Windows medya entegrasyonuna ve söz sağlayıcılarına bağlıdır.

## EXE oluşturma

Windows üzerinde `build_exe.bat` dosyasını çalıştır. Betik PyInstaller ve certifi paketlerini kurar veya günceller ve HTML motorunu içeren `dist\AuraLyrics.exe` dosyasını oluşturur.

## Proje dosyaları

- `auralyrics_v9.py` — uygulama ve Windows entegrasyonu
- `auralyrics_v9_engine.html` — görsel arayüz ve animasyon motoru
- `requirements.txt` — Python bağımlılıkları
- `build_exe.bat` — EXE oluşturma betiği
- `legacy/` — referans için saklanan önceki sürüm kaynak kodu

## Lisans

Proje [MIT Lisansı](LICENSE) ile sunulmaktadır.
