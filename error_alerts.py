import html
import logging
import secrets
import time
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from telegram.error import TelegramError


ROOT = Path(__file__).resolve().parent
OWNER_FILE = ROOT / '.log-owner'
LOG_FILE = ROOT / 'logs' / 'bot.log'
PAIR_COMMAND = '/logbagla '
log = logging.getLogger('yeb')
owner_id = None
pairing_code = None
next_alert = 0.0


def configure():
    global owner_id, pairing_code
    LOG_FILE.parent.mkdir(exist_ok=True)
    handler = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    log.addHandler(handler)
    try:
        config = OWNER_FILE.read_text(encoding='ascii').strip()
    except FileNotFoundError:
        config = PAIR_COMMAND + secrets.token_urlsafe(24)
        with OWNER_FILE.open('x', encoding='ascii') as file:
            file.write(config + '\n')
    if config.isdecimal() and int(config) > 0:
        owner_id = int(config)
    elif config.startswith(PAIR_COMMAND) and len(config.removeprefix(PAIR_COMMAND)) >= 32:
        pairing_code = config.removeprefix(PAIR_COMMAND)
    else:
        log.error('Hata bildirimi alıcı ayarı geçersiz. DM bildirimi kapalı.')


def log_error(stage, error, url=None):
    kind = type(error).__name__
    # Exception messages and update data can contain URLs, tokens or user content.
    frames = ' > '.join(
        f'{Path(frame.filename).name}:{frame.lineno} ({frame.name})'
        for frame in traceback.extract_tb(error.__traceback__)[-8:]
    )
    log.error('%s — %s%s%s', stage, kind, f' — {frames}' if frames else '',
              f' — bağlantı: {url}' if url else '')
    return kind


def chat_link(chat, message_id=None):
    username = getattr(chat, 'username', None)
    if username:
        return f'https://t.me/{username}' + (f'/{message_id}' if message_id else '')
    chat_id = str(getattr(chat, 'id', ''))
    if chat_id.startswith('-100'):
        base = f'https://t.me/c/{chat_id[4:]}'
        return f'{base}/{message_id}' if message_id else base
    return None


async def send_to_owner(bot, text, parse_mode=None):
    if owner_id is None:
        return False
    try:
        await bot.send_message(
            chat_id=owner_id, text=text, protect_content=True,
            parse_mode=parse_mode,
            connect_timeout=5, read_timeout=5, write_timeout=5, pool_timeout=5,
        )
    except TelegramError as error:
        log.warning('Hata bildirimi DM ile gönderilemedi — %s', type(error).__name__)
        return False
    return True


async def report(bot, stage, error, url=None, detail=None, chat=None, message_id=None):
    global next_alert
    kind = log_error(stage, error, url)
    now = time.monotonic()
    if owner_id is not None and now >= next_alert:
        next_alert = now + 60
        lines = [f'⚠️ Yeb downloader — {html.escape(stage)}', f'Hata: {html.escape(kind)}']
        if detail:
            lines.append(f'Neden: {html.escape(str(detail))}')
        if url:
            lines.append(f'Bağlantı: {html.escape(url)}')
        if chat is not None:
            if getattr(chat, 'type', None) == 'private':
                lines.append('Grup: DM')
            else:
                title = getattr(chat, 'title', None) or str(getattr(chat, 'id', ''))
                link = chat_link(chat, message_id)
                if link:
                    lines.append(
                        f'Grup: <a href="{html.escape(link, quote=True)}">{html.escape(title)}</a>'
                    )
                else:
                    lines.append(f'Grup: {html.escape(title)}')
        lines.append('Ayrıntı: logs/bot.log')
        await send_to_owner(bot, '\n'.join(lines), parse_mode='HTML')


async def on_error(update, context):
    chat = getattr(update, 'effective_chat', None) if update is not None else None
    message = getattr(update, 'effective_message', None) if update is not None else None
    await report(context.bot, 'Telegram güncellemesi işlenirken hata oluştu', context.error,
                 chat=chat, message_id=getattr(message, 'message_id', None))


async def pair(update, context):
    global owner_id, pairing_code
    chat = update.effective_chat
    user = update.effective_user
    if chat.type != 'private' or user.id != chat.id or owner_id is not None or pairing_code is None:
        return
    if len(context.args) != 1 or not context.args[0].isascii():
        return
    if not secrets.compare_digest(context.args[0], pairing_code):
        return

    temporary = OWNER_FILE.with_suffix('.tmp')
    temporary.write_text(f'{user.id}\n', encoding='ascii')
    temporary.replace(OWNER_FILE)
    owner_id = user.id
    pairing_code = None
    await test_alert(update, context)


async def test_alert(update, context):
    chat = update.effective_chat
    user = update.effective_user
    if chat.type != 'private' or user.id != chat.id or user.id != owner_id:
        return
    log.info('Sahip hesabı için hata bildirimi testi.')
    await send_to_owner(context.bot, '✅ Yeb downloader hata bildirimi testi. Bildirimler bu özel sohbete gelecek.')
