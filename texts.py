LANGUAGE_NAMES = {'tr': '🇹🇷 Türkçe', 'en': '🇬🇧 English'}

TEXTS = {
    'start.private': {
        'tr': 'Herkese açık bir medya bağlantısı gönder. Kaliteyi seçince indirme başlar.\n'
              'YouTube, Instagram, TikTok, X, Facebook ve PeerTube destekleniyor.',
        'en': 'Send a public media link. The download starts once you pick a quality.\n'
              'YouTube, Instagram, TikTok, X, Facebook and PeerTube are supported.',
    },
    'start.group': {
        'tr': 'Herkese açık bir video bağlantısı gönder; kalite menüsünü buraya çıkarırım.\n'
              'YouTube, Instagram, TikTok, X, Facebook ve PeerTube destekleniyor.',
        'en': 'Send a public media link and I will post the quality menu here.\n'
              'YouTube, Instagram, TikTok, X, Facebook and PeerTube are supported.',
    },
    'settings.title': {'tr': '⚙️ Ayarlar', 'en': '⚙️ Settings'},
    'settings.dm_only': {
        'tr': 'Ayarlar yalnızca özel sohbette açılır.',
        'en': 'Settings open only in a private chat.',
    },
    'settings.current': {
        'tr': 'Bu sohbetin dili: <b>{name}</b>',
        'en': 'Language of this chat: <b>{name}</b>',
    },
    'settings.groups': {
        'tr': 'Grup ayarları için bir grup seç:',
        'en': 'Pick a group to change its settings:',
    },
    'settings.no_groups': {
        'tr': 'Botu bir gruba eklediğinde grup ayarları burada listelenir.',
        'en': 'Once you add the bot to a group, its settings show up here.',
    },
    'settings.group_title': {
        'tr': '⚙️ {group}\n\nBu grubun dili: <b>{name}</b>',
        'en': '⚙️ {group}\n\nLanguage of this group: <b>{name}</b>',
    },
    'settings.only_admins': {
        'tr': 'Bu grubun dilini yalnızca grubun yöneticileri değiştirebilir.',
        'en': 'Only admins of that group can change its language.',
    },
    'settings.only_adder': {
        'tr': 'Bu grubun ayarlarını yalnızca botu gruba ekleyen yönetici açabilir.',
        'en': 'Only the admin who added the bot can open that group settings.',
    },
    'settings.saved': {
        'tr': 'Dil güncellendi: {name}',
        'en': 'Language updated: {name}',
    },
    'settings.manual_button': {'tr': '➕ Grup ekle', 'en': '➕ Add group'},
    'settings.manual_prompt': {
        'tr': 'Eklemek istediğin grubu seç: kendi grubunu buraya yönlendirebilir veya '
              '\u201cKanal/grup kimliği gir\u201d ile elle girebilirsin.',
        'en': 'Pick the group to add: forward a message from it here, or '
              '\u201cEnter a channel/group ID\u201d manually.',
    },
    'settings.manual_enter_id': {
        'tr': '✏️ Kanal/grup kimliği gir',
        'en': '✏️ Enter a channel/group ID',
    },
    'settings.manual_ask_id': {
        'tr': 'Grup veya kanalın sayısal kimliğini gönder (\u201c-100\u201d ile başlar). '
              'İpucu: bir grup/kanaldan gelen herhangi bir mesajı bana iletmen yeterli.',
        'en': 'Send the numeric ID of the group or channel (starts with \u201c-100\u201d). '
              'Tip: forwarding any message from that group/channel to me is enough.',
    },
    'settings.manual_need_admin': {
        'tr': 'Bu grubu eklemek için orada yönetici olman veya botu senin eklemiş olman gerekir.',
        'en': 'To add this group you must be an admin there or have added the bot.',
    },
    'settings.manual_added': {
        'tr': 'Grup eklendi: {group}',
        'en': 'Group added: {group}',
    },
    'settings.manual_invalid': {
        'tr': 'Geçerli bir grup/kanal kimliği değil. \u201c-100\u201d ile başlayan sayıyı gönder.',
        'en': 'Not a valid group/channel ID. Send a number starting with \u201c-100\u201d.',
    },
    'settings.manual_wrong_chat': {
        'tr': 'Bu gruptan ilettiğin mesaj bir grup/kanala ait değil.',
        'en': 'The forwarded message is not from a group or channel.',
    },
    'settings.manual_private': {
        'tr': 'Bu ayar yalnızca özel sohbette kullanılır.',
        'en': 'This option works only in a private chat.',
    },
    'settings.cancel': {'tr': '✖️ Vazgeç', 'en': '✖️ Cancel'},
    'settings.manual_cancel': {
        'tr': 'Grup ekleme iptal edildi.',
        'en': 'Adding a group was cancelled.',
    },
    'settings.back': {'tr': '⬅️ Gruplar', 'en': '⬅️ Groups'},
    'settings.support': {'tr': '👤 Bot sahibi', 'en': '👤 Bot owner'},
    'feedback.button': {
        'tr': '📝 Öneri & geri bildirim',
        'en': '📝 Suggestions & feedback',
    },
    'feedback.prompt': {
        'tr': '📝 Öneri veya geri bildirimini tek mesaj olarak yaz; sahibine ileteceğim.\nVazgeçmek için /start yazabilirsin.',
        'en': '📝 Write your suggestion or feedback in one message; I will forward it to the owner.\nSend /start to cancel.',
    },
    'feedback.sent': {
        'tr': '✅ Teşekkürler! Geri bildirimin sahibine iletildi.',
        'en': '✅ Thanks! Your feedback was sent to the owner.',
    },
    'feedback.failed': {
        'tr': '⚠️ Geri bildirim şu an iletilemedi. Lütfen biraz sonra tekrar dene.',
        'en': '⚠️ Could not send your feedback right now. Please try again later.',
    },
    'settings.language_hint': {
        'tr': 'Bağlantıyı gönderen kişi veya grup yöneticisi dili değiştirebilir.',
        'en': 'The link sender or a group admin can change the language.',
    },
    'menu.inspecting': {'tr': '🔍 Bağlantı inceleniyor…', 'en': '🔍 Checking the link…'},
    'menu.choose': {
        'tr': 'Kalite seç · {seconds} sn içinde seçilmezse en iyi kaliteyle indirilir:',
        'en': 'Pick a quality · best quality starts automatically in {seconds}s:',
    },
    'menu.prefetching': {
        'tr': '⬇️ En iyi kalite önceden indiriliyor: {bar} {percent}% · {speed} · {size}',
        'en': '⬇️ Pre-downloading best quality: {bar} {percent}% · {speed} · {size}',
    },
    'menu.prefetch_ready': {
        'tr': '✅ En iyi kalite hazır — seçim yapılmazsa hemen gönderilir.',
        'en': '✅ Best quality is ready — it will be sent right away if you don’t choose.',
    },
    'menu.none': {
        'tr': '⚠️ Telegram’a gönderilebilecek uygun kalite bulunamadı ({limit} sınırı).',
        'en': '⚠️ No quality fits the Telegram limit of {limit}.',
    },
    'menu.cancel': {'tr': '❌ İptal', 'en': '❌ Cancel'},
    'menu.cancelled': {'tr': 'İptal edildi.', 'en': 'Cancelled.'},
    'menu.cancelling': {'tr': 'İptal ediliyor…', 'en': 'Cancelling…'},
    'menu.already': {'tr': 'Bu işlem zaten başladı.', 'en': 'This job already started.'},
    'menu.expired': {
        'tr': 'Bu seçim artık geçerli değil. Bağlantıyı yeniden gönder.',
        'en': 'This choice expired. Send the link again.',
    },
    'menu.owner_only': {
        'tr': 'Kaliteyi yalnızca bağlantıyı gönderen kişi (veya grup yöneticisi) seçebilir.',
        'en': 'Only the link sender (or a group admin) can pick the quality.',
    },
    'menu.cancel_owner_only': {
        'tr': 'Bu indirmeyi yalnızca başlatan kişi iptal edebilir.',
        'en': 'Only the person who started this download can cancel it.',
    },
    'menu.unreachable': {
        'tr': 'Bu mesaj artık erişilebilir değil. Bağlantıyı yeniden gönder.',
        'en': 'This message is no longer reachable. Send the link again.',
    },
    'size.unknown': {'tr': 'boyut bilinmiyor', 'en': 'size unknown'},
    'photos.one': {'tr': '📷 Fotoğraf', 'en': '📷 Photo'},
    'photos.many': {'tr': '📷 {count} fotoğraf', 'en': '📷 {count} photos'},
    'caption.source': {'tr': '🔗 Kaynak', 'en': '🔗 Source'},
    'job.queued': {'tr': '⏳ {title}\n\nSırada…', 'en': '⏳ {title}\n\nQueued…'},
    'job.downloading': {'tr': '⬇️ {title}\n\n{percent}%', 'en': '⬇️ {title}\n\n{percent}%'},
    'job.uploading': {'tr': '📤 {title}\n\nGönderiliyor…', 'en': '📤 {title}\n\nUploading…'},
    'progress.download': {
        'tr': '⬇️ {title}\n\n{bar} {percent}%\n{speed} · {size}',
        'en': '⬇️ {title}\n\n{bar} {percent}%\n{speed} · {size}',
    },
    'progress.upload': {
        'tr': '📤 {title}\n\n{bar} {percent}%\n{speed} · {size}',
        'en': '📤 {title}\n\n{bar} {percent}%\n{speed} · {size}',
    },
    'job.done': {'tr': '✅ {title}', 'en': '✅ {title}'},
    'job.auto': {
        'tr': '🎯 En iyi kalite seçildi ({label})\n\n',
        'en': '🎯 Best quality picked ({label})\n\n',
    },
    'job.cancelled': {'tr': 'İptal edildi.', 'en': 'Cancelled.'},
    'error.inspect_timeout': {
        'tr': '⚠️ Bağlantı zaman aşımına uğradı. Tekrar dene.',
        'en': '⚠️ The link timed out. Try again.',
    },
    'error.inspect': {'tr': '⚠️ Bağlantı çözümlenemedi.', 'en': '⚠️ Could not read the link.'},
    'error.download_timeout': {
        'tr': '⚠️ İndirme zaman aşımına uğradı. Tekrar dene.',
        'en': '⚠️ The download timed out. Try again.',
    },
    'error.send': {
        'tr': '⚠️ Telegram gönderimi başarısız. Daha düşük kaliteyi deneyebilirsin.',
        'en': '⚠️ Telegram upload failed. Try a lower quality.',
    },
    'error.download': {
        'tr': '⚠️ İndirme sırasında bir hata oluştu.',
        'en': '⚠️ Something went wrong during the download.',
    },
    'error.unsupported': {
        'tr': 'Bu sitedeki bağlantı bu sürümde desteklenmiyor.',
        'en': 'This site is not supported in this version.',
    },
    'welcome.group': {
        'tr': 'Merhaba! Ben Yeb downloader. Özel sohbete geçmek, grup ayarlarını '
              'değiştirmek veya destek almak için aşağıdaki düğmeleri kullanabilirsin.',
        'en': 'Hi! I am Yeb downloader. Use the buttons below to open a private chat, '
              'change group settings or get support.',
    },
    'welcome.dm': {'tr': '⚙️ DM (Ayarlar)', 'en': '⚙️ DM (Settings)'},
    'welcome.support': {'tr': '💬 Destek', 'en': '💬 Support'},
    'support.button': {'tr': 'Destek', 'en': 'Support'},
    'greeting.reply': {'tr': 'Aleyküm selam', 'en': 'Aleyküm selam'},
}


def t(language, key, **values):
    entry = TEXTS.get(key)
    if entry is None:
        return key
    text = entry.get(language) or entry.get('tr') or key
    return text.format(**values) if values else text


def language_name(code):
    return LANGUAGE_NAMES.get(code, code)


def size_text(size, estimated, language='tr'):
    if size is None:
        return t(language, 'size.unknown')
    prefix = '~' if estimated else ''
    return f'{prefix}{size / 1_000_000:.1f} MB'
