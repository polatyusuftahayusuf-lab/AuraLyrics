# AuraLyrics Studio

Windows için canlı şarkı sözleri, hareketli tipografi ve albüm renklerine uyum sağlayan ışıklar.

[Windows x64 indir](https://github.com/polatyusuftahayusuf-lab/AuraLyrics/releases/download/v11.0.0/AuraLyrics-Rev6-Windows-x64.zip) · [Sürüm notları](https://github.com/polatyusuftahayusuf-lab/AuraLyrics/releases/tag/v11.0.0) · [English](README.md) · [Yapay zekâ ajanıyla kur](INSTALL-WITH-AI.md#türkçe-prompt)

![Sahneye uyarlanmış Noto emojileriyle Visual stili](docs/preview.webp)

## Öne çıkanlar

- **23 söz stili.** Night, karanlık sahnede kelimelerin yanında simgeler gösterir. Zoom kelimeleri sırayla büyütür. Visual önceki ve sonraki kelimeleri dikey olarak dizer.
- **Sahneye uyumlu emojiler.** Noto çizimlerini sahnenin renkleriyle, Google’ın özgün renkleriyle veya tek renkte göster. Paket 194 Noto çizimi ve 121 animasyon içerir. Türkçe ve İngilizce kelime eşleştirmesi cihazda yapılır.
- **Kendi sahneni ayarla.** Galeriyi gizle, albüm kapağını büyüt veya masaüstü aydınlatmasına geç. Stilleri sabitle ve sözlerin zamanını ince ayarla.
- **Windows oynatıcınla kullan.** Parça bilgileri Windows medya denetimlerinden alınır. Sözler çevrimiçi aranır. Yalnızca satır zamanı olan parçalarda kelime zamanları tahmin edilir.

## Hızlı başlangıç

1. Windows x64 ZIP dosyasını indir ve klasörün tamamını çıkart. Windows 10 veya 11 ve Microsoft Edge WebView2 Runtime gerekir.
2. **AuraLyrics-v11.exe** dosyasını aç. Parça algılama ve söz araması için **AuraMedia.exe** aynı klasörde kalmalı. Taşınabilir paket Python, Rust veya yapay zekâ modeli gerektirmez.
3. Spotify gibi uyumlu bir oynatıcıda müzik aç ve bir stil seç. Galeriyi gizlemek için sağ alttaki genişlet düğmesine bas.

Sessiz bir demo için `--preview` kullan. Uygulamayı sistem tepsisinden yeniden açabilir veya kapatabilirsin. Ayarlar EXE dosyalarının yanında saklanır.

## Derleme ve test

Windows için Python 3.12, MSVC hedefli kararlı Rust, Windows SDK içeren Visual Studio C++ Build Tools ve WebView2 kur. Proje klasöründe şu komutları çalıştır.

```powershell
python -m venv .venv
.\build_exe.bat
.\dist\AuraLyrics-v11.exe --preview
```

Yerel testler için `python -m unittest discover -s tests` ve `node tests/emoji-language.js` komutlarını kullan. Görüntüleme testleri için depoyu yerel sunucuda açıp `tests/render.html` sayfasına git.

## Lisans ve katkılar

AuraLyrics [MIT lisanslıdır](LICENSE). [Google Noto Emoji](studio/NOTO-CREDITS.txt) ve [Phosphor Icons](studio/PHOSPHOR-LICENSE.txt) için ayrı lisans bildirimleri pakete dahildir. [Değişiklik geçmişi](CHANGELOG.md)
