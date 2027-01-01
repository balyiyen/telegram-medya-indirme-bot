import asyncio
import html
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
from telegram import (
    BotCommand, Chat, InlineKeyboardButton, InlineKeyboardMarkup, InputFile,
    InputMediaPhoto, InputMediaVideo, MessageOriginChannel, MessageOriginChat,
    ReactionTypeEmoji, Update,
)
from telegram.error import TelegramError, TimedOut
from telegram.helpers import create_deep_linked_url
from telegram.ext import (
    Application, CallbackQueryHandler, ChatMemberHandler, CommandHandler,
    MessageHandler, TypeHandler, filters,
)

import error_alerts
import group_welcome
import maintenance
import media
import settings
import storage
import texts


load_dotenv()
logging.basicConfig(format='%(asctime)s %(levelname)s %(name)s %(message)s', level=logging.INFO)
logging.getLogger('httpx').setLevel(logging.WARNING)
log = logging.getLogger('yeb')

MAX_DOWNLOADS = 2
AUTO_SELECT_SECONDS = 30
CANCEL_DELETE_SECONDS = 5
URL_PATTERN = re.compile(r'https?://\S+')
# Uzun selam biçimi: "selamün aleyküm" (kısa "sa/slm/selam" tetiklemez).
# Büyük/küçük harf ve selamdan sonraki ek metin önemsiz; "ö/ü" yerine "o/u" yazımı da kabul.
GREETING_PATTERN = re.compile(r'selam[uü]n\s*aleyk[uü]m', re.IGNORECASE)
SUPPORT_URL = 'https://t.me/yeb_dbm'
jobs = {}
owners = {}
menus = {}
timers = {}
prefetches = {}
prefetch_tasks = set()
folder_locks = {}
running = {}
pending_add = {}
pending_feedback = set()
slots = asyncio.Semaphore(MAX_DOWNLOADS)
PREFETCH_INDEX = storage.CACHE / 'prefetch.json'
LINK_INDEX = storage.CACHE / 'links.json'


def lang(chat_id):
    return settings.language(chat_id)


def limit_text():
    return f'{media.UPLOAD_LIMIT / 1_000_000:.0f} MB'


def hold_folder(folder_id):
    folder_locks[folder_id] = folder_locks.get(folder_id, 0) + 1


def release_folder(folder_id):
    count = folder_locks.get(folder_id, 0) - 1
    if count > 0:
        folder_locks[folder_id] = count
    else:
        folder_locks.pop(folder_id, None)


def active_skip(*extra):
    skip = set(extra) | set(running) | set(folder_locks)
    skip.update(prefetch.storage_id for prefetch in prefetches.values())
    return skip


async def enforce_storage(*extra):
    removed = await asyncio.to_thread(storage.enforce, skip=active_skip(*extra))
    if removed:
        await asyncio.to_thread(forget_folders, removed)
    for item in removed:
        log.info('Depolama sınırı — eski iş silindi / %s', item)


def support_markup(language='tr', bot_username=None):
    buttons = []
    if bot_username:
        buttons.append(InlineKeyboardButton(
            texts.t(language, 'welcome.dm'),
            url=create_deep_linked_url(bot_username, 'ayarlar'),
        ))
    buttons.append(InlineKeyboardButton(texts.t(language, 'support.button'), url=SUPPORT_URL))
    return InlineKeyboardMarkup([buttons])


async def react(message, emoji):
    try:
        await message.set_reaction([ReactionTypeEmoji(emoji)] if emoji else [])
    except TelegramError:
        pass


async def visible_groups(user_id, bot):
    """Groups the user may manage: added by them, or where they are an admin."""
    groups = []
    for group in settings.known_groups():
        if group.get('added_by') == user_id:
            groups.append(group)
            continue
        if await is_chat_admin(group['id'], user_id, bot):
            groups.append(group)
    return groups


async def settings_text(chat_id, user_id, bot):
    language = lang(chat_id)
    groups = [g for g in await visible_groups(user_id, bot) if g['id'] != chat_id]
    lines = [
        texts.t(language, 'settings.title'),
        '',
        texts.t(language, 'settings.current', name=texts.language_name(language)),
        '',
        texts.t(language, 'settings.groups') if groups else texts.t(language, 'settings.no_groups'),
    ]
    buttons = [[
        InlineKeyboardButton(texts.language_name('tr'), callback_data=f'lang:tr:{chat_id}'),
        InlineKeyboardButton(texts.language_name('en'), callback_data=f'lang:en:{chat_id}'),
    ]]
    for group in groups:
        buttons.append([InlineKeyboardButton(
            f'⚙️ {group["title"][:40]}', callback_data=f'grp:{group["id"]}',
        )])
    buttons.append([InlineKeyboardButton(texts.t(language, 'settings.manual_button'), callback_data='add:start')])
    buttons.append([InlineKeyboardButton(texts.t(language, 'feedback.button'), callback_data='fb:start')])
    buttons.append([InlineKeyboardButton(texts.t(language, 'settings.support'), url=SUPPORT_URL)])
    return '\n'.join(lines), InlineKeyboardMarkup(buttons)


async def start(update, context):
    chat_id = update.effective_chat.id
    language = lang(chat_id)
    if update.effective_user and update.effective_user.id == chat_id:
        pending_feedback.discard(chat_id)
    if context.args == ['ayarlar']:
        if update.effective_chat.type != 'private':
            await update.message.reply_text(texts.t(language, 'settings.dm_only'))
            return
        text, markup = await settings_text(chat_id, update.effective_user.id, context.bot)
        await update.message.reply_text(text, reply_markup=markup, parse_mode='HTML')
        return
    if update.effective_chat.type != 'private':
        await update.message.reply_text(
            texts.t(language, 'start.group'),
            reply_markup=support_markup(language, context.bot.username),
            disable_web_page_preview=True,
        )
        return
    await update.message.reply_text(
        texts.t(language, 'start.private'),
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(texts.t(language, 'settings.title'), callback_data=f'menu:{chat_id}'),
                InlineKeyboardButton(texts.t(language, 'settings.support'), url=SUPPORT_URL),
            ],
            [InlineKeyboardButton(texts.t(language, 'feedback.button'), callback_data='fb:start')],
        ]),
        disable_web_page_preview=True,
    )


async def on_menu(update, context):
    query = update.callback_query
    data = query.data
    chat_type = update.effective_chat.type
    if data == 'fb:start':
        language = lang(update.effective_chat.id)
        if chat_type != 'private':
            await query.answer(texts.t(language, 'settings.dm_only'), show_alert=True)
            return
        await query.answer()
        pending_feedback.add(query.from_user.id)
        try:
            await query.edit_message_text(texts.t(language, 'feedback.prompt'))
        except TelegramError:
            pass
        return
    if data.startswith('menu:'):
        language = lang(update.effective_chat.id)
        if chat_type != 'private':
            await query.answer(texts.t(language, 'settings.dm_only'), show_alert=True)
            return
        await query.answer()
        text, markup = await settings_text(update.effective_chat.id, query.from_user.id, context.bot)
        try:
            await query.edit_message_text(text, reply_markup=markup, parse_mode='HTML')
        except TelegramError:
            pass
        return
    if data.startswith('grp:'):
        language = lang(update.effective_chat.id)
        target = int(data.split(':', 1)[1])
        if chat_type != 'private' or not any(
            g['id'] == target for g in await visible_groups(query.from_user.id, context.bot)
        ):
            await query.answer(texts.t(language, 'settings.only_adder'), show_alert=True)
            return
        await query.answer()
        target_language = lang(target)
        text = texts.t(target_language, 'settings.group_title',
                       group=settings.title(target) or str(target),
                       name=texts.language_name(target_language))
        markup = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(texts.language_name('tr'), callback_data=f'lang:tr:{target}'),
                InlineKeyboardButton(texts.language_name('en'), callback_data=f'lang:en:{target}'),
            ],
            [InlineKeyboardButton(texts.t(language, 'settings.back'),
                                  callback_data=f'menu:{update.effective_chat.id}')],
        ])
        try:
            await query.edit_message_text(text, reply_markup=markup, parse_mode='HTML')
        except TelegramError:
            pass
        return
    if data.startswith('lang:'):
        language = lang(update.effective_chat.id)
        _, code, raw_id = data.split(':', 2)
        target = int(raw_id)
        if chat_type != 'private':
            await query.answer(texts.t(language, 'settings.dm_only'), show_alert=True)
            return
        if target != update.effective_chat.id:
            allowed = await is_chat_admin(target, query.from_user.id, context.bot)
            if not allowed:
                allowed = any(g['id'] == target for g in await visible_groups(query.from_user.id, context.bot))
            if not allowed:
                await query.answer(texts.t(language, 'settings.only_adder'), show_alert=True)
                return
        settings.set_language(target, code)
        await query.answer(texts.t(lang(target), 'settings.saved', name=texts.language_name(code)))
        text, markup = await settings_text(update.effective_chat.id, query.from_user.id, context.bot)
        try:
            await query.edit_message_text(text, reply_markup=markup, parse_mode='HTML')
        except TelegramError:
            pass
        return
    if data.startswith('add:'):
        language = lang(update.effective_chat.id)
        if chat_type != 'private':
            await query.answer(texts.t(language, 'settings.manual_private'), show_alert=True)
            return
        value = data.split(':', 1)[1]
        if value == 'start':
            await query.answer()
            pending_add[query.from_user.id] = 'forward'
            markup = InlineKeyboardMarkup([
                [InlineKeyboardButton(texts.t(language, 'settings.manual_enter_id'),
                                      callback_data='add:manual')],
                [InlineKeyboardButton(texts.t(language, 'settings.cancel'),
                                      callback_data='add:cancel')],
            ])
            try:
                await query.edit_message_text(
                    texts.t(language, 'settings.manual_prompt'), reply_markup=markup,
                )
            except TelegramError:
                pass
            return
        if value == 'manual':
            await query.answer()
            pending_add[query.from_user.id] = 'text'
            markup = InlineKeyboardMarkup([[
                InlineKeyboardButton(texts.t(language, 'settings.cancel'), callback_data='add:cancel'),
            ]])
            try:
                await query.edit_message_text(
                    texts.t(language, 'settings.manual_ask_id'), reply_markup=markup,
                )
            except TelegramError:
                pass
            return
        if value == 'cancel':
            pending_add.pop(query.from_user.id, None)
            await query.answer()
            text, markup = await settings_text(update.effective_chat.id, query.from_user.id, context.bot)
            try:
                await query.edit_message_text(
                    texts.t(language, 'settings.manual_cancel') + '\n\n' + text,
                    reply_markup=markup, parse_mode='HTML',
                )
            except TelegramError:
                pass
            return
        await query.answer()
        return
    await query.answer()


async def on_message(update, context):
    message = update.message
    if not message:
        return
    if message.from_user and message.from_user.is_bot:
        return
    chat_type = update.effective_chat.type
    if chat_type not in ('private', 'group', 'supergroup'):
        return
    # Manuel grup ekleme: DM'de sıradaki mesaj (iletilen veya kimlik) grup eklemek için kullanılır.
    if chat_type == 'private' and message.from_user:
        step = pending_add.get(message.from_user.id)
        if step == 'forward':
            pending_add.pop(message.from_user.id, None)
            await add_group_from_forward(update, context)
            return
        if step == 'text':
            pending_add.pop(message.from_user.id, None)
            await add_group_from_text(update, context, message.text or message.caption or '')
            return
    if chat_type == 'private' and message.from_user:
        if message.from_user.id in pending_feedback:
            text = (message.text or message.caption or '').strip()
            if text:
                pending_feedback.discard(message.from_user.id)
                language = lang(message.chat_id)
                user = message.from_user
                who = f'{user.full_name} (@{user.username})' if user.username else f'{user.full_name} (ID {user.id})'
                note = f'📝 Yeni öneri / geri bildirim\nKim: {who}\n\n{text[:3000]}'
                sent = await error_alerts.send_to_owner(context.bot, note)
                await message.reply_text(texts.t(
                    language, 'feedback.sent' if sent else 'feedback.failed',
                ))
                return
    if not message.text and not message.caption:
        return
    text = message.text or message.caption or ''
    if chat_type in ('group', 'supergroup') and settings.title(update.effective_chat.id) is None:
        # Botun gördüğü grubu kaydet; böylece grup ayarları DM menüsünde listelenir.
        settings.remember_group(update.effective_chat.id, update.effective_chat.title or str(update.effective_chat.id))
    urls = [url for url in URL_PATTERN.findall(text) if media.source_for(url)]
    if GREETING_PATTERN.search(text):
        await message.reply_text(texts.t(lang(update.effective_chat.id), 'greeting.reply'))
        if not urls:
            return
    if not urls:
        # Sohbet gruplarında desteklenmeyen her bağlantıya cevap yazıp sohbeti doldurma.
        if chat_type == 'private' and URL_PATTERN.search(text):
            await message.reply_text(texts.t(lang(update.effective_chat.id), 'error.unsupported'))
        return
    if chat_type != 'private' and not message.from_user:
        return
    urls[0] = urls[0].rstrip('.,;:!?)]}')
    log.info('Bağlantı algılandı — %s / %s', chat_type, update.effective_chat.id)
    await react(message, '👀')
    context.application.create_task(offer(context, message, urls[0]), update=update)


def best_index(options):
    return next(
        (index for index, option in enumerate(options) if option.kind == 'video' and not option.mp3),
        0,
    )


async def offer(context, message, url):
    language = lang(message.chat_id)
    cached = cached_link(url)
    status = None
    if cached is not None:
        title, options = cached
        log.info('Bağlantı önbellekten alındı / %s', url)
    else:
        status = await message.reply_text(texts.t(language, 'menu.inspecting'), do_quote=True)
        try:
            async with slots:
                title, options = await media.inspect(url)
        except media.MediaError as error:
            log.warning('Medya analizi başarısız — %s', error)
            await error_alerts.report(message.get_bot(), 'Bağlantı analizi başarısız', error,
                                      url=url, detail=str(error), chat=message.chat,
                                      message_id=message.message_id)
            await react(message, None)
            await status.edit_text(f'⚠️ {error}')
            return
        except TimeoutError as error:
            await error_alerts.report(message.get_bot(), 'Bağlantı analizi zaman aşımına uğradı', error,
                                      url=url, chat=message.chat, message_id=message.message_id)
            await react(message, None)
            await status.edit_text(texts.t(language, 'error.inspect_timeout'))
            return
        except Exception as error:
            await error_alerts.report(message.get_bot(), 'Bağlantı analizi başarısız', error, url=url,
                                      chat=message.chat, message_id=message.message_id)
            await react(message, None)
            await status.edit_text(texts.t(language, 'error.inspect'))
            return
        if not options:
            await react(message, None)
            await status.edit_text(texts.t(language, 'menu.none', limit=limit_text()))
            return
        remember_link(url, title[:500], options)
    if not options:
        if status is not None:
            await react(message, None)
            await status.edit_text(texts.t(language, 'menu.none', limit=limit_text()))
        return
    job_id = uuid.uuid4().hex[:8]
    title = title[:500]
    # Müzikli fotoğraf gönderilerinde video seçeneğini (⭐) varsayılan yap; diğerlerinde sıra korunur.
    options = sorted(options, key=lambda option: 0 if option.kind == 'slideshow' else 1)
    default_index = best_index(options)
    jobs[job_id] = (message, url, title, options)
    owners[job_id] = message.from_user.id if message.from_user else None
    while len(jobs) > 200:
        clear_menu(next(iter(jobs)))
    buttons = [
        [InlineKeyboardButton(
            f'{"⭐ " if index == default_index else ""}'
            + (texts.t(language, 'photos.many', count=option.count) if option.kind == 'photos'
               else option.label if option.kind == 'slideshow'
               else f'{option.label} · {texts.size_text(option.size, option.estimated, language)}'),
            callback_data=f'd:{job_id}:{index}',
        )]
        for index, option in enumerate(options)
    ]
    buttons.extend(cancel_markup(job_id, language).inline_keyboard)
    menu_text = f'🎬 {title}\n\n' + texts.t(language, 'menu.choose', seconds=AUTO_SELECT_SECONDS)
    markup = InlineKeyboardMarkup(buttons)
    try:
        if status is None:
            status = await message.reply_text(
                menu_text, reply_markup=markup, do_quote=True, disable_web_page_preview=True,
            )
        else:
            await status.edit_text(menu_text, reply_markup=markup, disable_web_page_preview=True)
    except TelegramError as error:
        clear_menu(job_id)
        await error_alerts.report(message.get_bot(), 'Kalite menüsü gönderilemedi', error, url=url,
                                  chat=message.chat, message_id=message.message_id)
        return
    menus[job_id] = status
    timers[job_id] = context.application.create_task(menu_timeout(context, job_id))
    await start_prefetch(job_id, status, url, options, language, menu_text, markup)


def clear_menu(job_id, drop_owner=True):
    jobs.pop(job_id, None)
    if drop_owner:
        owners.pop(job_id, None)
    menus.pop(job_id, None)
    timer = timers.pop(job_id, None)
    if timer and not timer.done():
        timer.cancel()
    discard_prefetch(job_id)


async def menu_timeout(context, job_id):
    await asyncio.sleep(AUTO_SELECT_SECONDS)
    timers.pop(job_id, None)
    job = jobs.get(job_id)
    status = menus.get(job_id)
    if not job or status is None or job_id in running:
        return
    prefetch = prefetches.pop(job_id, None)
    clear_menu(job_id, drop_owner=False)
    source, url, title, options = job
    best = options[best_index(options)]
    log.info('Kalite seçilmedi — en iyi kalite otomatik seçildi (%s) / %s', best.label, job_id)
    cancel = asyncio.Event()
    task = context.application.create_task(
        process(status, source, url, title, best, job_id, cancel, auto=True, prefetch=prefetch),
    )
    running[job_id] = (task, cancel)


def cancel_markup(job_id, language='tr'):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(texts.t(language, 'menu.cancel'), callback_data=f'x:{job_id}:cancel'),
    ]])


late_deletes = set()


async def delete_later(message, delay=CANCEL_DELETE_SECONDS):
    try:
        await asyncio.sleep(delay)
        await message.delete()
    except (TelegramError, asyncio.CancelledError):
        pass


def schedule_delete(message, delay=CANCEL_DELETE_SECONDS):
    # "İptal edildi." mesajı bir süre sonra sohbetten kaldırılır.
    task = asyncio.create_task(delete_later(message, delay))
    late_deletes.add(task)
    task.add_done_callback(late_deletes.discard)


async def is_chat_admin(chat_id, user_id, bot):
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramError:
        return False
    return member.status in ('administrator', 'creator')


def job_owner(job_id):
    return owners.get(job_id)


async def add_group_from_forward(update, context):
    message = update.message
    language = lang(update.effective_chat.id)
    origin = getattr(message, 'forward_origin', None)
    chat = None
    if isinstance(origin, (MessageOriginChat, MessageOriginChannel)):
        chat = origin.sender_chat
    elif origin is not None:
        await message.reply_text(texts.t(language, 'settings.manual_wrong_chat'))
        return
    else:
        # İletilen mesaj değil: kullanıcı zaten grubun içinden yönlendirmiş olabilir.
        chat = message.chat
    if chat is None or getattr(chat, 'type', None) not in ('group', 'supergroup', 'channel'):
        await message.reply_text(texts.t(language, 'settings.manual_wrong_chat'))
        return
    await register_group(update, context, chat.id, chat.title or getattr(chat, 'username', None))


async def add_group_from_text(update, context, text):
    message = update.message
    language = lang(update.effective_chat.id)
    raw = (text or '').strip()
    if not raw.lstrip('-').isdigit():
        await message.reply_text(texts.t(language, 'settings.manual_invalid'))
        return
    await register_group(update, context, int(raw), None)


async def register_group(update, context, chat_id, title):
    message = update.message
    user_id = update.effective_user.id if update.effective_user else None
    language = lang(update.effective_chat.id)
    if chat_id >= 0:
        await message.reply_text(texts.t(language, 'settings.manual_invalid'))
        return
    allowed = await is_chat_admin(chat_id, user_id, context.bot)
    if not allowed:
        allowed = any(g['id'] == chat_id for g in settings.groups_for(user_id))
    if not allowed:
        await message.reply_text(texts.t(language, 'settings.manual_need_admin'))
        return
    name = title
    if not name:
        try:
            name = (await context.bot.get_chat(chat_id)).title
        except TelegramError:
            name = None
    if name:
        settings.set_title(chat_id, name)
    settings.remember_group(chat_id, name or str(chat_id), added_by=user_id)
    await message.reply_text(texts.t(language, 'settings.manual_added',
                                     group=name or str(chat_id)))


async def on_button(update, context):
    query = update.callback_query
    action, job_id, value = query.data.split(':', 2)
    language = lang(update.effective_chat.id)
    active = running.get(job_id)
    if active:
        task, cancel = active
        owner = job_owner(job_id)
        allowed = owner is None or owner == query.from_user.id
        if not allowed and update.effective_chat.type in ('group', 'supergroup'):
            allowed = await is_chat_admin(update.effective_chat.id, query.from_user.id, context.bot)
        if action == 'x' and not task.done() and allowed:
            cancel.set()
            await query.answer(texts.t(language, 'menu.cancelling'))
        elif action == 'x' and not task.done():
            await query.answer(texts.t(language, 'menu.cancel_owner_only'))
        else:
            await query.answer(texts.t(language, 'menu.already'))
        return
    job = jobs.get(job_id)
    if not job:
        await query.answer(texts.t(language, 'menu.expired'))
        return
    source, url, title, options = job
    owner = job_owner(job_id)
    if owner is not None and owner != query.from_user.id:
        allowed = update.effective_chat.type in ('group', 'supergroup') and await is_chat_admin(
            update.effective_chat.id, query.from_user.id, context.bot
        )
        if not allowed:
            await query.answer(texts.t(language, 'menu.owner_only'))
            return
    if query.message is None:
        await query.answer(texts.t(language, 'menu.unreachable'), show_alert=True)
        return
    index = int(value) if action == 'd' else None
    if index is not None and index >= len(options):
        await query.answer(texts.t(language, 'menu.expired'))
        return
    await query.answer()
    if jobs.pop(job_id, None) is None:
        return
    if action == 'x':
        clear_menu(job_id)
        await react(source, None)
        try:
            edited = await query.edit_message_text(texts.t(language, 'menu.cancelled'))
        except TelegramError:
            edited = None
        schedule_delete(edited if hasattr(edited, 'delete') else query.message)
        return
    prefetch = prefetches.pop(job_id, None)
    if prefetch is not None and prefetch.index != index:
        # Farklı kalite seçildi: ön indirme arka planda sessizce sürer ve önbellekte kalır.
        prefetch.handler = None
        prefetch = None
    clear_menu(job_id, drop_owner=False)
    cancel = asyncio.Event()
    task = context.application.create_task(
        process(query.message, source, url, title, options[index], job_id, cancel,
                prefetch=prefetch),
        update=update,
    )
    running[job_id] = (task, cancel)


def progress_bar(percent):
    percent = max(0.0, min(100.0, percent or 0.0))
    filled = int(round(percent / 10))
    return '█' * filled + '░' * (10 - filled)


def speed_label(bps):
    if not bps or bps <= 0:
        return '—'
    if bps >= 1_000_000:
        return f'{bps / 1_000_000:.1f} MB/s'
    return f'{bps / 1_000:.0f} KB/s'


def amount_label(done, total):
    done = done or 0
    done_mb = f'{done / 1_000_000:.1f} MB'
    if total:
        return f'{done_mb} / {total / 1_000_000:.1f} MB'
    return done_mb


def progress_fields(percentages, stats, streams):
    total_percent = min(100, sum(percentages.values()) / max(1, streams))
    done = sum(value[0] or 0 for value in stats.values())
    totals = [value[1] for value in stats.values() if value[1]]
    total_bytes = sum(totals) if len(totals) == len(percentages) else None
    total_speed = sum(value[2] or 0 for value in stats.values())
    return (
        progress_bar(total_percent), f'{total_percent:.0f}',
        speed_label(total_speed), amount_label(done, total_bytes),
    )


class Prefetch:
    """Menü açıkken en iyi kaliteyi arka planda indirir; seçim buna göre yapılır."""

    def __init__(self, job_id, index, url, quality, status, language, menu_text, markup,
                 storage_id=None):
        self.job_id = job_id
        self.index = index
        self.url = url
        self.quality = quality
        self.status = status
        self.language = language
        self.menu_text = menu_text
        self.markup = markup
        self.storage_id = storage_id or job_id
        self.task = None
        self.handler = None
        self.percentages = {}
        self.stats = {}
        self.last_edit = 0.0
        self.ready = False

    def active(self):
        return self.handler is None and prefetches.get(self.job_id) is self

    async def show_menu_progress(self):
        if not self.active():
            return
        bar, percent, speed, size = progress_fields(
            self.percentages, self.stats, self.quality.streams,
        )
        text = self.menu_text + '\n\n' + texts.t(
            self.language, 'menu.prefetching',
            bar=bar, percent=percent, speed=speed, size=size,
        )
        try:
            await self.status.edit_text(
                text, reply_markup=self.markup, disable_web_page_preview=True,
            )
        except TelegramError:
            pass

    async def show_ready(self):
        if not self.active():
            return
        text = self.menu_text + '\n\n' + texts.t(self.language, 'menu.prefetch_ready')
        try:
            await self.status.edit_text(
                text, reply_markup=self.markup, disable_web_page_preview=True,
            )
        except TelegramError:
            pass

    async def on_progress(self, stream, percent, downloaded=None, total=None, speed=None):
        self.percentages[stream] = percent
        self.stats[stream] = (downloaded, total, speed)
        if self.handler is not None:
            await self.handler(stream, percent, downloaded, total, speed)
            return
        if prefetches.get(self.job_id) is not self:
            return
        now = time.monotonic()
        if now - self.last_edit < 2:
            return
        self.last_edit = now
        await self.show_menu_progress()


def quality_key(quality):
    return [
        quality.kind or 'video', quality.selector or '',
        bool(quality.mp3), int(quality.count or 0),
    ]


def load_prefetch_index():
    try:
        data = json.loads(PREFETCH_INDEX.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_prefetch_index(data):
    try:
        PREFETCH_INDEX.parent.mkdir(parents=True, exist_ok=True)
        temporary = PREFETCH_INDEX.with_name(PREFETCH_INDEX.name + '.tmp')
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        temporary.replace(PREFETCH_INDEX)
    except OSError:
        log.warning('Ön indirme kaydı yazılamadı.')


def load_links():
    try:
        data = json.loads(LINK_INDEX.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_links(data):
    try:
        LINK_INDEX.parent.mkdir(parents=True, exist_ok=True)
        temporary = LINK_INDEX.with_name(LINK_INDEX.name + '.tmp')
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        temporary.replace(LINK_INDEX)
    except OSError:
        log.warning('Bağlantı önbelleği yazılamadı.')


def option_to_dict(option):
    return {
        'label': option.label,
        'selector': option.selector,
        'size': option.size,
        'estimated': bool(option.estimated),
        'streams': int(option.streams or 1),
        'mp3': bool(option.mp3),
        'kind': option.kind or 'video',
        'count': int(option.count or 0),
    }


def option_from_dict(item):
    if not isinstance(item, dict) or not isinstance(item.get('label'), str):
        return None
    size = item.get('size')
    if isinstance(size, bool) or not isinstance(size, (int, float, type(None))):
        return None
    try:
        return media.Quality(
            label=item['label'],
            selector=str(item.get('selector') or ''),
            size=int(size) if size is not None else None,
            estimated=bool(item.get('estimated')),
            streams=int(item.get('streams') or 1),
            mp3=bool(item.get('mp3')),
            kind=str(item.get('kind') or 'video'),
            count=int(item.get('count') or 0),
        )
    except (TypeError, ValueError):
        return None


def cached_link(url):
    entry = load_links().get(url)
    if not isinstance(entry, dict):
        return None
    options = []
    for item in entry.get('options') or []:
        option = option_from_dict(item)
        if option is None:
            return None
        options.append(option)
    if not options:
        return None
    title = entry.get('title')
    if not isinstance(title, str) or not title:
        title = 'Medya'
    detail = entry.get('detail')
    if isinstance(detail, list) and len(detail) == 2 and all(isinstance(x, str) for x in detail):
        media.DETAILS[url] = (detail[0], detail[1])
    else:
        media.DETAILS.pop(url, None)
    return title, options


def remember_link(url, title, options):
    data = load_links()
    old = data.get(url) if isinstance(data.get(url), dict) else {}
    detail = media.DETAILS.get(url)
    detail_data = list(detail) if isinstance(detail, tuple) and len(detail) == 2 else None
    folders = old.get('folders') if isinstance(old.get('folders'), list) else []
    if not folders:
        preview = load_prefetch_index().get(url)
        if isinstance(preview, dict) and isinstance(preview.get('folder'), str):
            folders = [preview['folder']]
    data[url] = {
        'title': title,
        'options': [option_to_dict(option) for option in options],
        'detail': detail_data,
        'folders': folders,
        'updated': time.time(),
    }
    if len(data) > 1000:
        oldest = sorted(
            data.items(),
            key=lambda pair: pair[1].get('updated', 0) if isinstance(pair[1], dict) else 0,
        )
        for key, _ in oldest[:len(data) - 800]:
            data.pop(key, None)
    save_links(data)


def remember_link_folder(url, folder_id):
    data = load_links()
    entry = data.get(url)
    if not isinstance(entry, dict):
        return
    folders = entry.get('folders') if isinstance(entry.get('folders'), list) else []
    if folders == [folder_id]:
        return
    entry['folders'] = [folder_id]
    data[url] = entry
    save_links(data)


def forget_folders(folder_ids):
    # 10 GB sınırında silinen klasörlerin bağlantı ve ön indirme kayıtlarını temizle.
    removed = set(folder_ids)
    if not removed:
        return
    prefetch_data = load_prefetch_index()
    changed = False
    for url, entry in list(prefetch_data.items()):
        if isinstance(entry, dict) and entry.get('folder') in removed:
            prefetch_data.pop(url, None)
            changed = True
    if changed:
        save_prefetch_index(prefetch_data)
    links = load_links()
    changed = False
    for url, entry in list(links.items()):
        if not isinstance(entry, dict):
            links.pop(url, None)
            changed = True
            continue
        folders = entry.get('folders') if isinstance(entry.get('folders'), list) else []
        if not any(folder in removed for folder in folders):
            continue
        remaining = [folder for folder in folders if folder not in removed]
        if remaining:
            entry['folders'] = remaining
            links[url] = entry
        else:
            links.pop(url, None)
        changed = True
    if changed:
        save_links(links)


def cached_prefetch_paths(url, quality):
    data = load_prefetch_index()
    entry = data.get(url)
    if not isinstance(entry, dict) or entry.get('quality') != quality_key(quality):
        return None
    folder_id = entry.get('folder')
    files = entry.get('files')
    if not isinstance(folder_id, str) or not isinstance(files, list) or not files:
        return None
    directory = storage.CACHE / 'isler' / folder_id
    paths = [directory / str(name) for name in files]
    if all(path.is_file() for path in paths):
        return folder_id, paths
    data.pop(url, None)
    save_prefetch_index(data)
    return None


def remember_prefetch(url, quality, folder_id, path):
    paths = list(path) if isinstance(path, (list, tuple)) else [path]
    data = load_prefetch_index()
    data[url] = {
        'quality': quality_key(quality),
        'folder': folder_id,
        'files': [Path(item).name for item in paths],
    }
    save_prefetch_index(data)


def prefetch_done(task):
    prefetch_tasks.discard(task)
    if task.cancelled():
        return
    try:
        task.exception()
    except BaseException:
        pass


async def prefetch_worker(prefetch):
    folder_id = prefetch.storage_id
    hold_folder(folder_id)
    try:
        directory = storage.folder(folder_id)
        log.info('Ön indirme başladı (%s) / %s', prefetch.quality.label, folder_id)
        try:
            async with slots:
                await prefetch.show_menu_progress()
                path = await media.download(
                    prefetch.url, prefetch.quality, directory, prefetch.on_progress,
                )
        except asyncio.CancelledError:
            storage.remove(folder_id)
            raise
        except Exception as error:
            log.warning('Ön indirme başarısız — %s / %s', error, folder_id)
            storage.remove(folder_id)
            return error
        prefetch.ready = True
        remember_prefetch(prefetch.url, prefetch.quality, folder_id, path)
        remember_link_folder(prefetch.url, folder_id)
        log.info('Ön indirme hazır (%s) / %s', prefetch.quality.label, folder_id)
        await prefetch.show_ready()
        try:
            await enforce_storage()
        except Exception:
            log.warning('Depolama temizliği yapılamadı.')
        return path
    finally:
        release_folder(folder_id)


async def start_prefetch(job_id, status, url, options, language, menu_text, markup):
    index = best_index(options)
    quality = options[index]
    cached = cached_prefetch_paths(url, quality)
    if cached is not None:
        folder_id, paths = cached
        remember_link_folder(url, folder_id)
        prefetch = Prefetch(
            job_id, index, url, quality, status, language, menu_text, markup,
            storage_id=folder_id,
        )
        prefetch.ready = True
        future = asyncio.get_running_loop().create_future()
        future.set_result(paths)
        prefetch.task = future
        prefetches[job_id] = prefetch
        await prefetch.show_ready()
        return
    prefetch = Prefetch(
        job_id, index, url, quality, status, language, menu_text, markup,
        storage_id=f'pf-{job_id}',
    )
    prefetches[job_id] = prefetch
    task = asyncio.create_task(prefetch_worker(prefetch))
    prefetch.task = task
    prefetch_tasks.add(task)
    task.add_done_callback(prefetch_done)


def discard_prefetch(job_id):
    # Ön indirmeyi iptal etme: menüden ayır, arka planda indirip önbelleğe yazsın.
    prefetch = prefetches.pop(job_id, None)
    if prefetch is not None:
        prefetch.handler = None
    return prefetch


class UploadState:
    def __init__(self):
        self.total = 0
        self.read_bytes = 0
        self.started = 0.0


class UploadStream:
    def __init__(self, handle, state):
        self._handle = handle
        self._state = state

    def read(self, size=-1):
        data = self._handle.read(size)
        self._state.read_bytes += len(data)
        return data

    def __getattr__(self, name):
        return getattr(self._handle, name)


async def process(status, source, url, title, quality, job_id, cancel, auto=False, prefetch=None):
    language = lang(status.chat_id)
    origin_chat = getattr(source, 'chat', None) or status.chat
    origin_message_id = getattr(source, 'message_id', None)
    markup = cancel_markup(job_id, language)
    last_edit = time.monotonic()
    percentages = prefetch.percentages if prefetch is not None else {}
    stats = prefetch.stats if prefetch is not None else {}
    prefix = texts.t(language, 'job.auto', label=quality.label) if auto else ''
    storage_id = prefetch.storage_id if prefetch is not None else job_id
    hold_folder(storage_id)

    async def show(text, keyboard=None):
        try:
            await status.edit_text(text, reply_markup=keyboard)
        except TelegramError:
            pass

    async def on_progress(stream, percent, downloaded=None, total=None, speed=None):
        nonlocal last_edit
        percentages[stream] = percent
        stats[stream] = (downloaded, total, speed)
        if cancel.is_set() or time.monotonic() - last_edit < 2:
            return
        last_edit = time.monotonic()
        bar, percent_text, speed_text, size_text = progress_fields(
            percentages, stats, quality.streams,
        )
        await show(prefix + texts.t(
            language, 'progress.download', title=title,
            bar=bar, percent=percent_text, speed=speed_text, size=size_text,
        ), markup)

    if prefetch is not None:
        prefetch.handler = on_progress

    async def download_fresh():
        directory = storage.folder(job_id)
        async with slots:
            await show(prefix + texts.t(
                language, 'progress.download', title=title,
                bar=progress_bar(0), percent='0', speed='—', size=amount_label(0, None),
            ), markup)
            return await media.download(url, quality, directory, on_progress)

    async def work():
        try:
            if prefetch is not None:
                result = await asyncio.shield(prefetch.task)
                if isinstance(result, Exception):
                    raise result
                path = result
            else:
                path = await download_fresh()
            upload = UploadState()

            async def upload_watch():
                while True:
                    await asyncio.sleep(1.2)
                    if upload.total:
                        elapsed = max(0.1, time.monotonic() - upload.started)
                        percent = min(100.0, upload.read_bytes * 100 / upload.total)
                        speed = upload.read_bytes / elapsed
                        await show(prefix + texts.t(
                            language, 'progress.upload', title=title,
                            bar=progress_bar(percent), percent=f'{percent:.0f}',
                            speed=speed_label(speed),
                            size=amount_label(upload.read_bytes, upload.total),
                        ))

            await show(prefix + texts.t(
                language, 'progress.upload', title=title,
                bar=progress_bar(0), percent='0', speed='—', size=amount_label(0, None),
            ))
            watcher = asyncio.create_task(upload_watch())
            try:
                await send(status.get_bot(), status.chat_id, path, title, quality, language,
                           reply_to=getattr(source, 'message_id', None), url=url,
                           upload=upload)
            finally:
                watcher.cancel()
                try:
                    await watcher
                except (asyncio.CancelledError, Exception):
                    pass
            storage.touch(storage_id)
        finally:
            if prefetch is None:
                storage.remove(job_id)
            else:
                storage.touch(storage_id)

    try:
        if prefetch is not None:
            if not prefetch.ready:
                bar, percent_text, speed_text, size_text = progress_fields(
                    percentages, stats, quality.streams,
                )
                await show(prefix + texts.t(
                    language, 'progress.download', title=title,
                    bar=bar, percent=percent_text, speed=speed_text, size=size_text,
                ), markup)
        else:
            await show(prefix + texts.t(language, 'job.queued', title=title), markup)
        worker = asyncio.create_task(work())
        cancellation = asyncio.create_task(cancel.wait())
        try:
            done, _ = await asyncio.wait((worker, cancellation), return_when=asyncio.FIRST_COMPLETED)
            if worker in done:
                await worker
                # Başarıda yalnızca medya mesajı kalsın; durum/menü mesajını sil.
                try:
                    await status.delete()
                except TelegramError:
                    await show(texts.t(language, 'job.done', title=title))
            else:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
                await show(texts.t(language, 'job.cancelled'))
                schedule_delete(status)
        finally:
            cancellation.cancel()
            if not worker.done():
                worker.cancel()
            await asyncio.gather(worker, cancellation, return_exceptions=True)
    except media.MediaError as error:
        log.warning('Medya indirme başarısız — %s', error)
        await error_alerts.report(status.get_bot(), 'Medya indirilemedi', error,
                                  url=url, detail=str(error), chat=origin_chat,
                                  message_id=origin_message_id)
        await show(f'⚠️ {error}')
    except TimeoutError as error:
        await error_alerts.report(status.get_bot(), 'İndirme zaman aşımına uğradı', error, url=url,
                                  chat=origin_chat, message_id=origin_message_id)
        await show(texts.t(language, 'error.download_timeout'))
    except TelegramError as error:
        await error_alerts.report(status.get_bot(), 'Telegram dosya gönderimi başarısız', error,
                                  url=url, detail=str(error), chat=origin_chat,
                                  message_id=origin_message_id)
        await show(texts.t(language, 'error.send'))
    except Exception as error:
        await error_alerts.report(status.get_bot(), 'İndirme sırasında hata oluştu', error, url=url,
                                  chat=origin_chat, message_id=origin_message_id)
        await show(texts.t(language, 'error.download'))
    finally:
        running.pop(job_id, None)
        owners.pop(job_id, None)
        if prefetch is not None:
            prefetch.handler = None
        await react(source, None)
        try:
            await enforce_storage()
        except Exception:
            log.warning('Depolama temizliği yapılamadı.')
        finally:
            release_folder(storage_id)


SEND_TIMEOUT = 600
ALBUM_LIMIT = 10


def build_caption(title, url, language='tr'):
    title = (title or '').strip()
    description = ''
    if url:
        detail = media.DETAILS.get(url)
        if detail and detail[0].strip() == title:
            description = detail[1]
    body = title
    if description and description != title:
        # Başlık açıklamanın kısaltılmış hali olabilir; aynı metni iki kez yazma.
        short_title = ' '.join(title.replace('…', '.').split()).rstrip('. ').strip()
        long_description = ' '.join(description.split())
        if short_title and short_title in long_description:
            body = description
        elif title and description in title:
            body = title
        else:
            body = f'{title}\n\n{description}' if title else description
    body = body[:800].strip()
    parts = []
    if body:
        parts.append(f'<blockquote expandable>{html.escape(body)}</blockquote>')
    label = html.escape(texts.t(language, 'caption.source'))
    href = html.escape(url or '', quote=True)
    source = f'<a href="{href}">{label}</a>' if url else label
    parts.append(source)
    return '\n'.join(parts)


async def send(bot, chat_id, path, title, quality, language='tr', reply_to=None, url=None,
               upload=None):
    display_title = title
    if quality.kind in ('photos', 'slideshow') and (title or '').startswith('📷'):
        display_title = ''
    caption = build_caption(display_title, url, language)
    reply = {}
    if reply_to:
        reply = {'reply_to_message_id': reply_to, 'allow_sending_without_reply': True}
    handles = []

    def prepared(file_path):
        if upload is None:
            return file_path
        handle = file_path.open('rb')
        handles.append(handle)
        upload.total += file_path.stat().st_size
        if not upload.started:
            upload.started = time.monotonic()
        return InputFile(UploadStream(handle, upload), filename=file_path.name,
                         read_file_handle=False)

    try:
        if isinstance(path, (list, tuple)):
            if len(path) == 1:
                path = path[0]
            else:
                await send_album(bot, chat_id, path, caption, reply, upload)
                return
        payload = prepared(path)

        async def deliver():
            if quality.kind == 'photos':
                return await bot.send_photo(
                    chat_id, payload, caption=caption, parse_mode='HTML', **reply,
                    read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
                )
            if quality.mp3:
                return await bot.send_audio(
                    chat_id, payload, title=title[:64], caption=caption, parse_mode='HTML', **reply,
                    read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
                )
            if path.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                return await bot.send_photo(
                    chat_id, payload, caption=caption, parse_mode='HTML', **reply,
                    read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
                )
            if path.suffix.lower() == '.mp4':
                return await bot.send_video(
                    chat_id, payload, caption=caption, parse_mode='HTML',
                    supports_streaming=True, **reply,
                    read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
                )
            return await bot.send_document(
                chat_id, payload, caption=caption, parse_mode='HTML', **reply,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )

        try:
            await deliver()
        except TimedOut:
            log.warning('Telegram dosya gönderimi zaman aşımına uğradı.')
            raise
    finally:
        for handle in handles:
            handle.close()


async def send_album(bot, chat_id, paths, caption, reply=None, upload=None):
    reply = reply or {}
    photos = [p for p in paths if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')][:ALBUM_LIMIT]
    if not photos:
        for path in paths[:ALBUM_LIMIT]:
            await bot.send_document(
                chat_id, path, caption=caption, parse_mode='HTML', **reply,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )
        return
    handles = []
    try:
        media_items = []
        for index, path in enumerate(paths[:ALBUM_LIMIT]):
            # InputMedia yolları file:// URI'ye çevirir; yerel Bot API olmadan bu reddedilir.
            handle = path.open('rb')
            handles.append(handle)
            item_class = (
                InputMediaVideo if path.suffix.lower() in ('.mp4', '.mov', '.webm')
                else InputMediaPhoto
            )
            if upload is not None:
                upload.total += path.stat().st_size
                if not upload.started:
                    upload.started = time.monotonic()
                content = InputFile(UploadStream(handle, upload), filename=path.name,
                                    attach=True, read_file_handle=False)
            else:
                content = handle
            media_items.append(item_class(
                content, filename=path.name,
                caption=caption if index == 0 else None,
                parse_mode='HTML' if index == 0 else None,
            ))
        try:
            await bot.send_media_group(
                chat_id, media_items, **reply,
                read_timeout=SEND_TIMEOUT, write_timeout=SEND_TIMEOUT,
            )
        except TimedOut:
            log.warning('Telegram albüm gönderimi zaman aşımına uğradı.')
            raise
    finally:
        for handle in handles:
            handle.close()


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


def build_application(token):
    builder = (
        Application.builder().token(token)
        .application_class(BotApplication)
        .post_init(post_init)
        .read_timeout(30).write_timeout(300).connect_timeout(30).pool_timeout(30)
        .get_updates_read_timeout(30)
    )
    base_url = os.getenv('YEB_API_URL')
    if base_url:
        builder = builder.base_url(base_url).base_file_url(
            os.getenv('YEB_FILE_URL', base_url.replace('/bot', '/file/bot')),
        ).local_mode(True)
    return builder.build()


def register_handlers(application):
    application.add_handler(TypeHandler(Update, maintenance.guard), group=-2)
    application.add_handler(CommandHandler(['start', 'help', 'yardim'], start))
    application.add_handler(ChatMemberHandler(group_welcome.welcome, ChatMemberHandler.MY_CHAT_MEMBER), group=-1)
    application.add_handler(CommandHandler('logbagla', error_alerts.pair, filters=filters.ChatType.PRIVATE))
    application.add_handler(CommandHandler('logtest', error_alerts.test_alert, filters=filters.ChatType.PRIVATE))
    application.add_handler(CallbackQueryHandler(
        on_menu, pattern=r'^(?:menu:-?\d+|grp:-?\d+|lang:(?:tr|en):-?\d+|add:(?:start|manual|cancel)|fb:start)$',
    ))
    application.add_handler(CallbackQueryHandler(
        on_button, pattern=r'^(?:d:[a-f0-9]{8}:[0-9]|x:[a-f0-9]{8}:cancel)$',
    ))
    application.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & ~filters.COMMAND, on_message,
    ))
    application.add_handler(MessageHandler(
        (filters.ChatType.GROUP | filters.ChatType.SUPERGROUP)
        & (filters.TEXT | filters.CAPTION) & ~filters.COMMAND, on_message,
    ))
    application.add_error_handler(error_alerts.on_error)


def main():
    error_alerts.configure()
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        log.error('Telegram bot tokenı ayarlanmamış.')
        raise SystemExit('.env içinde TELEGRAM_BOT_TOKEN boş.')
    application = build_application(token)
    register_handlers(application)
    try:
        application.run_polling(allowed_updates=maintenance.ALLOWED_UPDATES)
    except Exception as error:
        error_alerts.log_error('Bot çalışması durdu', error)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
