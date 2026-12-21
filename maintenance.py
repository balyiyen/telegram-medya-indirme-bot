import logging
import os
import re
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, ApplicationHandlerStop, ChatMemberHandler, TypeHandler

from group_welcome import welcome


STATE_FILE = Path(__file__).resolve().with_name('.maintenance')
TURKEY_TIME = timezone(timedelta(hours=3))
ALLOWED_UPDATES = (Update.MESSAGE, Update.CALLBACK_QUERY, Update.MY_CHAT_MEMBER)
log = logging.getLogger('yeb')


def begin(minutes):
    end = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    temporary = STATE_FILE.with_name('.maintenance.tmp')
    temporary.write_text(end.isoformat(), encoding='ascii')
    temporary.replace(STATE_FILE)


def finish():
    try:
        STATE_FILE.unlink()
    except FileNotFoundError:
        return False
    return True


def notice():
    try:
        end = datetime.fromisoformat(STATE_FILE.read_text(encoding='ascii').strip())
        if end.tzinfo is None:
            raise ValueError
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return '🛠 Yeb downloader şu anda bakımda. Tahmini bitiş saati güncelleniyor.'
    remaining = (end - datetime.now(timezone.utc)).total_seconds()
    if remaining <= 0:
        return '🛠 Yeb downloader şu anda bakımda. Tahmini bitiş saati geçti; yeni süre henüz belirlenmedi.'
    return (f'🛠 Yeb downloader şu anda bakımda.\n'
            f'Tahmini bitiş: {end.astimezone(TURKEY_TIME):%d.%m.%Y %H:%M} (Türkiye saati, '
            f'yaklaşık {ceil(remaining / 60)} dk).')


async def guard(update, context):
    text = notice()
    if text is None:
        return
    if update.callback_query:
        await update.callback_query.answer(text, show_alert=True)
    elif update.message and update.effective_chat:
        message = update.message
        if update.effective_chat.type == 'private':
            await message.reply_text(text)
        elif update.effective_chat.type in ('group', 'supergroup'):
            content = message.text or message.caption or ''
            directed_command = re.match(rf'^/\w+@{re.escape(context.bot.username)}(?:\s|$)', content, re.I)
            if directed_command or re.search(r'https?://\S+', content, re.I):
                await message.reply_text(text, do_quote=True)
    if not update.my_chat_member:
        raise ApplicationHandlerStop


def main():
    load_dotenv(STATE_FILE.with_name('.env'))
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)
    app = Application.builder().token(os.environ['TELEGRAM_BOT_TOKEN']).build()
    app.add_handler(TypeHandler(Update, guard), group=-1)
    app.add_handler(ChatMemberHandler(welcome, ChatMemberHandler.MY_CHAT_MEMBER))
    app.run_polling(allowed_updates=ALLOWED_UPDATES)


if __name__ == '__main__':
    main()
