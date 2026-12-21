import asyncio
import logging
import os
import re
import tempfile
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, ReactionTypeEmoji, Update
from telegram.error import TelegramError, TimedOut
from telegram.ext import Application, CallbackQueryHandler, ChatMemberHandler, CommandHandler, MessageHandler, TypeHandler, filters

import error_alerts
import group_welcome
import maintenance
import media


load_dotenv()
logging.basicConfig(format='%(asctime)s %(levelname)s %(name)s %(message)s', level=logging.INFO)
logging.getLogger('httpx').setLevel(logging.WARNING)
log = logging.getLogger('yeb')

MAX_DOWNLOADS = 2
AUTO_SELECT_SECONDS = 30
URL_PATTERN = re.compile(r'https?://\S+')
jobs = {}
owners = {}
menus = {}
timers = {}
running = {}
slots = asyncio.Semaphore(MAX_DOWNLOADS)


def size_text(size, estimated):
    if size is None:
        return 'boyut bilinmiyor'
    prefix = '~' if estimated else ''
    return f'{prefix}{size / 1_000_000:.1f} MB'


SUPPORT_URL = 'https://t.me/yeb_dbm'


def support_markup():
    return InlineKeyboardMarkup([[InlineKeyboardButton('Destek', url=SUPPORT_URL)]])


async def react(message, emoji):
    try:
        await message.set_reaction([ReactionTypeEmoji(emoji)] if emoji else [])
    except TelegramError:
        pass


async def start(update, context):
    chat_type = update.effective_chat.type
    if context.args == ['ayarlar']:
        if chat_type != 'private':
            return
        await update.message.reply_text(
            '⚙️ Ayarlar\n\n'
            'Şimdilik varsayılan ayarlar geçerli: Türkçe dil, en yüksek uygun kalite önerilir.\n'
            'Grup ayarları ve dil seçimi sonraki sürümde buraya eklenecek.\n'
            'Destek: https://t.me/yeb_dbm'
        )
        return
    if update.effective_chat.type != 'private':
        await update.message.reply_text(
            'Herkese açık bir video bağlantısı gönder; kalite menüsünü buraya çıkarırım.\n'
            'YouTube, Instagram, TikTok, X, Facebook ve PeerTube destekleniyor.',
            reply_markup=support_markup(),
            disable_web_page_preview=True,
        )
        return
    await update.message.reply_text(
        'Herkese açık bir video bağlantısı gönder. Kaliteyi seçince indirme başlar.\n'
        'YouTube, Instagram, TikTok, X, Facebook ve Blender PeerTube destekleniyor.\n'
        'Destek: https://t.me/yeb_dbm'
    )


async def on_message(update, context):
    message = update.message
    if not message:
        return
    if not message.text and not message.caption:
        return
    if message.from_user and message.from_user.is_bot:
        return
    chat_type = update.effective_chat.type
    if chat_type not in ('private', 'group', 'supergroup'):
        return
    text = message.text or message.caption or ''
    urls = [url for url in URL_PATTERN.findall(text) if media.source_for(url)]
    if not urls:
        # Sohbet gruplarında desteklenmeyen her bağlantıya cevap yazıp sohbeti doldurma.
        if chat_type == 'private' and URL_PATTERN.search(text):
            await message.reply_text('Bu sitedeki bağlantı bu sürümde desteklenmiyor.')
        return
    if chat_type != 'private' and not message.from_user:
        return
    urls[0] = urls[0].rstrip('.,;:!?)]}')
    log.info('Bağlantı algılandı — %s / %s', chat_type, update.effective_chat.id)
    await react(message, '👀')
    context.application.create_task(offer(context, message, urls[0]), update=update)


async def offer(context, message, url):
    status = await message.reply_text('🔍 Bağlantı inceleniyor…', do_quote=True)
    try:
        async with slots:
            title, options = await media.inspect(url)
    except media.MediaError as error:
        log.warning('Medya analizi başarısız — %s', error)
        await react(message, None)
        await status.edit_text(f'⚠️ {error}')
        return
    except TimeoutError as error:
        await error_alerts.report(message.get_bot(), 'Bağlantı analizi zaman aşımına uğradı', error)
        await react(message, None)
        await status.edit_text('⚠️ Bağlantı zaman aşımına uğradı. Tekrar dene.')
        return
    except Exception as error:
        await error_alerts.report(message.get_bot(), 'Bağlantı analizi başarısız', error)
        await react(message, None)
        await status.edit_text('⚠️ Bağlantı çözümlenemedi.')
        return
    if not options:
        await react(message, None)
        await status.edit_text('⚠️ Telegram’a gönderilebilecek uygun kalite bulunamadı (50 MB sınırı).')
        return
    job_id = uuid.uuid4().hex[:8]
    title = title[:500]
    jobs[job_id] = (message, url, title, options)
    owners[job_id] = message.from_user.id if message.from_user else None
    while len(jobs) > 200:
        oldest = next(iter(jobs))
        clear_menu(oldest)
    buttons = [
        [InlineKeyboardButton(
            f'{"⭐ " if index == 0 else ""}{q.label} · {size_text(q.size, q.estimated)}',
            callback_data=f'd:{job_id}:{index}',
        )]
        for index, q in enumerate(options)
    ]
    buttons.extend(cancel_markup(job_id).inline_keyboard)
    try:
        await status.edit_text(
            f'🎬 {title}\n\nKalite seç · {AUTO_SELECT_SECONDS} sn içinde seçilmezse en iyi kaliteyle indirilir:',
            reply_markup=InlineKeyboardMarkup(buttons),
            disable_web_page_preview=True,
        )
    except TelegramError as error:
        clear_menu(job_id)
        await error_alerts.report(message.get_bot(), 'Kalite menüsü gönderilemedi', error)
        return
    menus[job_id] = status
    timers[job_id] = context.application.create_task(menu_timeout(context, job_id))


def clear_menu(job_id, drop_owner=True):
    jobs.pop(job_id, None)
    if drop_owner:
        owners.pop(job_id, None)
    menus.pop(job_id, None)
    timer = timers.pop(job_id, None)
    if timer and not timer.done():
        timer.cancel()


async def menu_timeout(context, job_id):
    await asyncio.sleep(AUTO_SELECT_SECONDS)
    timers.pop(job_id, None)
    job = jobs.get(job_id)
    status = menus.get(job_id)
    if not job or status is None or job_id in running:
        return
    clear_menu(job_id, drop_owner=False)
    source, url, title, options = job
    best = next((q for q in options if not q.mp3), options[0])
    log.info('Kalite seçilmedi — en iyi kalite otomatik seçildi (%s) / %s', best.label, job_id)
    cancel = asyncio.Event()
    task = context.application.create_task(
        process(status, source, url, title, best, job_id, cancel, auto=True),
    )
    running[job_id] = (task, cancel)


def cancel_markup(job_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton('❌ İptal', callback_data=f'x:{job_id}:cancel')]])


async def is_chat_admin(chat_id, user_id, bot):
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramError:
        return False
    return member.status in ('administrator', 'creator')


def job_owner(job_id):
    return owners.get(job_id)


async def on_button(update, context):
    query = update.callback_query
    action, job_id, value = query.data.split(':', 2)
    active = running.get(job_id)
    if active:
        task, cancel = active
        owner = job_owner(job_id)
        allowed = owner is None or owner == query.from_user.id
        if not allowed and update.effective_chat.type in ('group', 'supergroup'):
            allowed = await is_chat_admin(update.effective_chat.id, query.from_user.id, context.bot)
        if action == 'x' and not task.done() and allowed:
            cancel.set()
            await query.answer('İptal ediliyor…')
        elif action == 'x' and not task.done():
            await query.answer('Bu indirmeyi yalnızca başlatan kişi iptal edebilir.')
        else:
            await query.answer('Bu işlem zaten başladı.')
        return
    job = jobs.get(job_id)
    if not job:
        await query.answer('Bu seçim artık geçerli değil. Bağlantıyı yeniden gönder.')
        return
    source, url, title, options = job
    owner = job_owner(job_id)
    if owner is not None and owner != query.from_user.id:
        if update.effective_chat.type in ('group', 'supergroup') and await is_chat_admin(
            update.effective_chat.id, query.from_user.id, context.bot
        ):
            pass
        else:
            await query.answer('Kaliteyi yalnızca bağlantıyı gönderen kişi (veya grup yöneticisi) seçebilir.')
            return
    if query.message is None:
        await query.answer('Bu mesaj artık erişilebilir değil. Bağlantıyı yeniden gönder.', show_alert=True)
        return
    await query.answer()
    if action == 'x':
        clear_menu(job_id)
        await react(source, None)
        try:
            await query.edit_message_text('İptal edildi.')
        except TelegramError:
            pass
        return
    index = int(value)
    if index >= len(options):
        return
    clear_menu(job_id, drop_owner=False)
    cancel = asyncio.Event()
    task = context.application.create_task(
        process(query.message, source, url, title, options[index], job_id, cancel), update=update,
    )
    running[job_id] = (task, cancel)


async def process(status, source, url, title, quality, job_id, cancel, auto=False):
    markup = cancel_markup(job_id)
    last_edit = time.monotonic()
    percentages = {}
    prefix = f'🎯 En iyi kalite seçildi ({quality.label})\n\n' if auto else ''

    async def show(text, keyboard=None):
        try:
            await status.edit_text(text, reply_markup=keyboard)
        except TelegramError:
            pass

    async def on_progress(stream, percent):
        nonlocal last_edit
        percentages[stream] = percent
        if cancel.is_set() or time.monotonic() - last_edit < 2:
            return
        last_edit = time.monotonic()
        total = min(100, sum(percentages.values()) / quality.streams)
        await show(f'{prefix}⬇️ {title}\n\n%{total:.0f}', markup)

    async def work():
        async with slots:
            with tempfile.TemporaryDirectory(prefix='yeb-') as directory:
                await show(f'{prefix}⬇️ {title}\n\n%0', markup)
                path = await media.download(url, quality, Path(directory), on_progress)
                await show(f'{prefix}📤 {title}\n\nGönderiliyor…')
                await send(status.get_bot(), status.chat_id, path, title, quality.mp3)

    try:
        await show(f'{prefix}⏳ {title}\n\nSırada…', markup)
        worker = asyncio.create_task(work())
        cancellation = asyncio.create_task(cancel.wait())
        try:
            done, _ = await asyncio.wait((worker, cancellation), return_when=asyncio.FIRST_COMPLETED)
            if worker in done:
                await worker
                await show(f'✅ {title}')
            else:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
                await show('İptal edildi.')
        finally:
            cancellation.cancel()
            if not worker.done():
                worker.cancel()
            await asyncio.gather(worker, cancellation, return_exceptions=True)
    except media.MediaError as error:
        log.warning('Medya indirme başarısız — %s', error)
        await show(f'⚠️ {error}')
    except TimeoutError as error:
        await error_alerts.report(status.get_bot(), 'İndirme zaman aşımına uğradı', error)
        await show('⚠️ İndirme zaman aşımına uğradı. Tekrar dene.')
    except TelegramError as error:
        await error_alerts.report(status.get_bot(), 'Telegram dosya gönderimi başarısız', error)
        await show('⚠️ Telegram gönderimi başarısız. Daha düşük kaliteyi deneyebilirsin.')
    except Exception as error:
        await error_alerts.report(status.get_bot(), 'İndirme sırasında hata oluştu', error)
        await show('⚠️ İndirme sırasında bir hata oluştu.')
    finally:
        running.pop(job_id, None)
        owners.pop(job_id, None)
        await react(source, None)


SEND_TIMEOUT = 600


async def send(bot, chat_id, path, title, is_audio):
    caption = title[:1000]

    async def deliver():
        if is_audio:
            return await bot.send_audio(
                chat_id, path, title=title[:64], caption=caption,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )
        if path.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
            return await bot.send_photo(
                chat_id, path, caption=caption,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )
        if path.suffix.lower() == '.mp4':
            return await bot.send_video(
                chat_id, path, caption=caption, supports_streaming=True,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )
        return await bot.send_document(
            chat_id, path, caption=caption,
            read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
        )

    try:
        await deliver()
    except TimedOut:
        log.warning('Telegram dosya gönderimi zaman aşımına uğradı.')
        raise


class BotApplication(Application):
    async def start(self):
        await super().start()
        if maintenance.finish():
            log.info('Bakım bitti. Bot yeniden hizmette.')


async def post_init(application):
    try:
        await application.bot.set_my_commands([
            BotCommand('start', 'Başlat / yardım'),
            BotCommand('yardim', 'Yardım'),
        ])
    except TelegramError:
        log.warning('Komut listesi ayarlanamadı.')


def main():
    error_alerts.configure()
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        log.error('Telegram bot tokenı ayarlanmamış.')
        raise SystemExit('.env içinde TELEGRAM_BOT_TOKEN boş.')
    application = (
        Application.builder().token(token)
        .application_class(BotApplication)
        .post_init(post_init)
        .read_timeout(30).write_timeout(300).connect_timeout(30).pool_timeout(30)
        .get_updates_read_timeout(30)
        .build()
    )
    application.add_handler(TypeHandler(Update, maintenance.guard), group=-2)
    application.add_handler(CommandHandler(['start', 'help', 'yardim'], start))
    application.add_handler(ChatMemberHandler(group_welcome.welcome, ChatMemberHandler.MY_CHAT_MEMBER), group=-1)
    application.add_handler(CommandHandler('logbagla', error_alerts.pair, filters=filters.ChatType.PRIVATE))
    application.add_handler(CommandHandler('logtest', error_alerts.test_alert, filters=filters.ChatType.PRIVATE))
    application.add_handler(CallbackQueryHandler(on_button, pattern=r'^(?:d:[a-f0-9]{8}:[0-9]|x:[a-f0-9]{8}:cancel)$'))
    application.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, on_message,
    ))
    application.add_handler(MessageHandler(
        (filters.ChatType.GROUP | filters.ChatType.SUPERGROUP)
        & (filters.TEXT | filters.CAPTION) & ~filters.COMMAND, on_message,
    ))
    application.add_error_handler(error_alerts.on_error)
    try:
        application.run_polling(allowed_updates=maintenance.ALLOWED_UPDATES)
    except Exception as error:
        error_alerts.log_error('Bot çalışması durdu', error)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
