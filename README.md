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
- **Kalite düğmeleri:** Her kalite için boyut (tahmini veya kesin) ve en yüksek uygun kaliteye ⭐ işareti. En iyi kalite menü açıkken arka planda indirilmeye başlar; 30 saniye içinde seçim yapılmazsa ya da ⭐ seçilirse hemen gönderilir. Başka kalite seçilirse ön indirme iptal edilmez, arka planda tamamlanıp önbellekte saklanır; aynı bağlantı yeniden gönderildiğinde kalite menüsü yeniden analiz edilmeden önbellekten anında gelir ve en iyi kalite tekrar indirilmeden bu kopyadan gönderilir. 10 GB sınırı için eski medya silindiğinde ilgili bağlantı kaydı da temizlenir.
- **Medya türü:** Video mümkünse oynatılabilir Telegram videosu, fotoğraf fotoğraf olarak, çoklu fotoğraf albüm olarak, uygun içerikte MP3 ses olarak gönderilir. Şarkılı TikTok fotoğraf gönderilerinde ek olarak “🎬 Video” seçeneği sunulur (fotoğraflar FFmpeg ile şarkı eşliğinde videoya çevrilir).
- **İlerleme ve iptal:** İndirme sırasında yüzde gösterilir; hem sırada beklerken hem indirirken iptal edilebilir.
- **👀 tepkisi:** Desteklenen bağlantı fark edilir edilmez kaynak mesaja tepki verilir.
- **Tek içerik:** Playlist veya kanal bağlantısı gönderilse bile yalnızca ilk içerik alınır.
- **Eşzamanlılık:** Aynı anda en fazla 2 indirme. Kullanıcı başına kota yok.
- **Grup ayarları ve TR/EN dil:** DM'de `/start ayarlar` ile grup listesine ulaş; her grubun dilini (varsayılan Türkçe) yalnızca o grubun yöneticisi veya botu ekleyen kişi değiştirebilir. Tüm bot mesajları seçilen dilde gösterilir.
- **Otomatik temizlik:** Geçici indirme klasörü 10 GB'ı aşınca en eski işler silinir; disk şişmez.
- **Bakım modu:** Güncelleme sırasında bota yazan herkes tahmini bitiş saatini görür; yeni sürüm başlayınca bakım otomatik kapanır.
- **Hata bildirimi:** Hatalar `logs/bot.log` dosyasına yazılır; beklenmeyen hataların özeti yalnızca eşleştirilmiş sahibin DM'ine gider (dakikada en fazla 1 mesaj).
- **Grup karşılama:** Bot gruba eklendiğinde "DM (Ayarlar)" ve "Destek" düğmeli karşılama mesajı gönderir.
- **Büyük medya (isteğe bağlı):** 50 MB üstü dosyalar için yerel Bot API sunucusuyla 2000 MB'a kadar gönderim. Ayrıntı: [Yerel Bot API sunucusu](#yerel-bot-api-sunucusu-büyük-dosyalar).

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
- **Grup ayarları / dil:** DM'de `/start ayarlar` yaz (veya karşılama mesajındaki **DM (Ayarlar)** düğmesi). Açılan menüde kendi dilini ve botu eklediğin grupların dilini değiştirebilirsin. Bir grubun dilini yalnızca o grubun yöneticileri değiştirebilir.
- **Hata bildirimleri:** Proje klasöründeki `.log-owner` dosyasındaki `/logbagla ...` satırını botun DM'ine gönder. Eşleşme onaylanınca bildirimler oraya gelir. `/logtest` ile deneyebilirsin.

## Yerel Bot API sunucusu (büyük dosyalar)

Telegram Cloud API 50 MB sınırı yüzünden büyük videolar gönderilemez. Kendi makinenizde çalışan **yerel Bot API sunucusu** ile bu sınır 2000 MB'a çıkar.

1. `botapi\telegram-bot-api.exe` gerekir. Depoda binary yoktur (`.gitignore` dışında tutulur). Windows x64 build'ini [SwissCore92/telegram-bot-api-bin](https://github.com/SwissCore92/telegram-bot-api-bin/releases) sayfasından indir, zip'i `botapi\` klasörüne aç. **Güvenlik:** üçüncü taraf build'dir; indirdiğin zip'in SHA256'sını yayıncının verdiği değerle karşılaştır, gerekirse resmi [tdlib/telegram-bot-api](https://github.com/tdlib/telegram-bot-api) kaynağından kendin derle.
2. [my.telegram.org/apps](https://my.telegram.org/apps) adresinden `api_id` ve `api_hash` al.
3. `.env` dosyasına ekle:

```ini
TELEGRAM_API_ID=1234567
TELEGRAM_API_HASH=abcdef0123456789abcdef0123456789
YEB_API_URL=http://127.0.0.1:8081/bot
YEB_FILE_URL=http://127.0.0.1:8081/file/bot
YEB_UPLOAD_LIMIT=2000000000
```

4. Sunucuyu başlat: `botapi-baslat.cmd` (ayrı bir pencerede çalışır, açık kalmalı).
5. Botu yeniden başlat: `baslat.cmd`.

Sunucu kapalıyken `YEB_API_URL` açık kalırsa bot bağlanamaz; büyük dosya kullanmayacaksan bu satırları `.env`'den kaldır ve `YEB_UPLOAD_LIMIT`'i sil (varsayılan 50 MB).

## Windows'ta otomatik başlatma

- `kur-otomatik-baslat.cmd` → botu oturum açılışında otomatik başlatan Görev Zamanlayıcı görevi ("Yeb downloader") oluşturur.
- `kaldir-otomatik-baslat.cmd` → görevi kaldırır.
- Yerel Bot API sunucusunu da otomatik başlatmak istersen aynı yöntemi `botapi-baslat.cmd` için ayrı bir görevle uygulayabilirsin.

## Bilmen gerekenler

- **50 MB sınırı:** Telegram Cloud Bot API'si botların 50 MB'tan büyük dosya göndermesine izin vermez. Daha büyük dosyalar için [yerel Bot API sunucusu](#yerel-bot-api-sunucusu-büyük-dosyalar) kurulabilir. Sınırı aşan kaliteler listede hiç gösterilmez.
- **Site engelleri:** Instagram, X ve Facebook zaman zaman bot erişimini engeller. Bağlantı herkese açık olsa da indirme başarısız olabilir.
- **Telif ve kullanım:** İndirdiğin içeriğin kullanım hakkı sana aittir. Bu araç yalnızca teknik bir indirme aracıdır.
- **Site kuralları ve ban riski:** YouTube, Instagram, TikTok, X ve Facebook kullanım şartlarında otomatik erişimi ve izinsiz indirmeyi yasaklar. Bu araç hesap çerezi kullanmadığı için hesabın değil, çalıştığı makinenin IP'si risk altındadır: çok sık indirmede "Sign in to confirm you're not a bot", 403/429 veya geçici IP engeli görülebilir. Engeller genelde birkaç saat–birkaç gün sürer; ev bağlantısından ve yavaş tempoda kullanmak riski düşürür.

## Dosyalar

| Dosya | Görev |
| --- | --- |
| `bot.py` | Telegram giriş noktası, kalite menüsü, indirme akışı, ayarlar menüsü |
| `media.py` | `yt-dlp` / `gallery-dl` çağrıları, kalite/boyut hesabı, indirme |
| `texts.py` | TR/EN metin sözlüğü |
| `settings.py` | Grup kimlikleri ve dil tercihleri (`.settings.json`) |
| `storage.py` | Geçici indirme klasörü ve 10 GB otomatik temizlik |
| `error_alerts.py` | Log dosyası, sahip eşleştirme, DM bildirimi |
| `maintenance.py` | Bakım modu yanıtlayıcısı |
| `group_welcome.py` | Gruba eklenince karşılama mesajı |
| `baslat.cmd` | Windows için tek tıkla başlatma |
| `kur-otomatik-baslat.cmd` | Oturum açılışında otomatik başlatma görevi |
| `botapi-baslat.cmd` | Yerel Bot API sunucusunu başlatma |

## Gizlilik

Depoda token, API anahtarı, kullanıcı kimliği veya kişisel veri **yoktur**. Çalışma sırasında oluşan `.env`, `logs/`, `.log-owner`, `.maintenance`, `.settings.json` ve `cache/` dosya/klasörleri `.gitignore` ile hariç tutulur. `botapi/` içindeki üçüncü taraf binary'ler de depoya eklenmez.

---

<p align="center">
  <b>balyiyen</b> · <a href="https://t.me/yeb_dbm">Telegram</a> · <a href="https://github.com/balyiyen?tab=repositories">Diğer araçlar</a>
</p>

<p align="center"><sub>Vibecoding ile geliştirildi.</sub></p>
