<p align="right"><b>🇹🇷 Türkçe</b> · <a href="README.en.md">🇬🇧 English</a></p>

# Yeb downloader

Telegram botu: herkese açık medya bağlantısını analiz eder, kalite/boyut düğmeleri çıkarır ve seçtiğin içeriği Telegram'a gönderir.

<p align="center">
  <img alt="" src="https://img.shields.io/badge/Python%203.11%2B-3776AB?logo=python&logoColor=white&style=flat-square">
  <img alt="" src="https://img.shields.io/badge/Telegram-bot-26A5E4?logo=telegram&logoColor=white&style=flat-square">
  <img alt="" src="https://img.shields.io/badge/yt--dlp-powered-ff0000?style=flat-square">
  <img alt="" src="https://img.shields.io/badge/license-MIT-green?style=flat-square">
</p>

## Özellikler

- **Bağlantı analizi:** YouTube, Instagram, TikTok, X/Twitter, Facebook ve PeerTube (`yt-dlp` desteklediği ölçüde).
- **Kalite düğmeleri:** Her kalite için boyut (tahmini veya kesin) ve en yüksek uygun kaliteye ⭐ işareti. 30 saniye içinde seçim yapılmazsa en iyi video kalitesi otomatik indirilir.
- **Medya türü:** Video mümkünse oynatılabilir Telegram videosu, fotoğraf fotoğraf olarak, uygun içerikte MP3 ses olarak gönderilir.
- **İlerleme ve iptal:** İndirme sırasında yüzde gösterilir; hem sırada beklerken hem indirirken iptal edilebilir.
- **👀 tepkisi:** Desteklenen bağlantı fark edilir edilmez kaynak mesaja tepki verilir.
- **Tek içerik:** Playlist veya kanal bağlantısı gönderilse bile yalnızca ilk içerik alınır.
- **Eşzamanlılık:** Aynı anda en fazla 2 indirme. Kullanıcı başına kota yok.
- **Bakım modu:** Güncelleme sırasında bota yazan herkes tahmini bitiş saatini görür; yeni sürüm başlayınca bakım otomatik kapanır.
- **Hata bildirimi:** Hatalar `logs/bot.log` dosyasına yazılır; beklenmeyen hataların özeti yalnızca eşleştirilmiş sahibin DM'ine gider (dakikada en fazla 1 mesaj).
- **Grup karşılama:** Bot gruba eklendiğinde "DM (Ayarlar)" ve "Destek" düğmeli karşılama mesajı gönderir.

> Yalnızca herkese açık içerik. Hesap çerezi/oturumu kullanılmaz; özel veya giriş gerektiren içerik indirilemez.

## Ekran görüntüleri

| Kalite menüsü | Telegram'a teslim |
| --- | --- |
| ![](docs/01-kalite.jpg) | ![](docs/02-teslim.jpg) |

## Gereksinimler

- Windows 10/11 (Linux ve macOS'ta da çalışır)
- Python 3.11 veya üzeri
- **FFmpeg** (MP3 ve video birleştirme için) — `winget install Gyan.FFmpeg`
- **Node.js** (YouTube'nin bazı formatları için) — `winget install OpenJS.NodeJS.LTS`

## Kurulum

1. Telegram'da [@BotFather](https://t.me/BotFather) ile bot oluştur ve token'ı al.
2. **Bakım** BotFather'da `/setprivacy` → botunu seç → `Disable` yap. Bu olmadan bot grup mesajlarını okuyamaz. Botu bu ayardan **önce** bir gruba eklediysen gruptan çıkarıp yeniden ekle.
3. Bu depoyu indir ve klasörde bir terminal aç.
4. `.env.example` dosyasını `.env` olarak kopyala, `TELEGRAM_BOT_TOKEN` satırına token'ı yaz.
5. Çalıştır:

```powershell
.\baslat.cmd
```

İlk çalıştırmada sanal ortam kurulur ve bağımlılıklar yüklenir; sonraki çalıştırmalar doğrudan açılır.

Elle kurulum:

```powershell
py -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python bot.py
```

## Kullanım

- **DM:** Bağlantıyı gönder, kaliteyi seç. Hepsi bu.
- **Grup:** Botu gruba ekle, gruba bağlantı gönder. Kalite menüsü grubun içinde çıkar; indirmeyi başlatan kişi (veya grup yöneticisi) kaliteyi seçebilir ve iptal edebilir. `/start` ve `/yardim` gruplarda da çalışır.
- **Hata bildirimleri:** Proje klasöründeki `.log-owner` dosyasındaki `/logbagla ...` satırını botun DM'ine gönder. Eşleşme onaylanınca bildirimler oraya gelir. `/logtest` ile deneyebilirsin.

## Bilmen gerekenler

- **50 MB sınırı:** Telegram Cloud Bot API'si botların 50 MB'tan büyük dosya göndermesine izin vermez. Daha büyük dosyalar için [Local Bot API Server](https://github.com/tdlib/telegram-bot-api) gerekir; bu sürümde kurulu değil. Sınırı aşan kaliteler listede hiç gösterilmez.
- **Site engelleri:** Instagram, X ve Facebook zaman zaman bot erişimini engeller. Bağlantı herkese açık olsa da indirme başarısız olabilir.
- **Telif ve kullanım:** İndirdiğin içeriğin kullanım hakkı sana aittir. Bu araç yalnızca teknik bir indirme aracıdır.
- **Site kuralları ve ban riski:** YouTube, Instagram, TikTok, X ve Facebook kullanım şartlarında otomatik erişimi ve izinsiz indirmeyi yasaklar. Bu araç hesap çerezi kullanmadığı için hesabın değil, çalıştığı makinenin IP'si risk altındadır: çok sık indirmede "Sign in to confirm you're not a bot", 403/429 veya geçici IP engeli görülebilir. Engeller genelde birkaç saat–birkaç gün sürer; ev bağlantısından ve yavaş tempoda kullanmak riski düşürür.

## Dosyalar

| Dosya | Görev |
| --- | --- |
| `bot.py` | Telegram giriş noktası, kalite menüsü, indirme akışı |
| `media.py` | `yt-dlp` çağrıları, kalite/boyut hesabı, indirme |
| `error_alerts.py` | Log dosyası, sahip eşleştirme, DM bildirimi |
| `maintenance.py` | Bakım modu yanıtlayıcısı |
| `group_welcome.py` | Gruba eklenince karşılama mesajı |
| `baslat.cmd` | Windows için tek tıkla başlatma |

## Gizlilik

Depoda token, API anahtarı, kullanıcı kimliği veya kişisel veri **yoktur**. Çalışma sırasında oluşan `.env`, `logs/`, `.log-owner` ve `.maintenance` dosyaları `.gitignore` ile hariç tutulur.

---

<p align="center">
  <b>balyiyen</b> · <a href="https://t.me/yeb_dbm">Telegram</a> · <a href="https://github.com/balyiyen?tab=repositories">Diğer araçlar</a>
</p>

<p align="center"><sub>Vibecoding ile geliştirildi.</sub></p>
