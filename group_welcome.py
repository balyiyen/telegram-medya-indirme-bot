from telegram import Chat, ChatMember, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.helpers import create_deep_linked_url

import settings
import texts


SUPPORT_URL = 'https://t.me/yeb_dbm'


def is_member(member):
    return member.status in (ChatMember.MEMBER, ChatMember.ADMINISTRATOR, ChatMember.OWNER) or (
        member.status == ChatMember.RESTRICTED and member.is_member
    )


async def welcome(update, context):
    member_update = update.my_chat_member
    chat = member_update.chat
    if chat.type not in (Chat.GROUP, Chat.SUPERGROUP):
        return
    if is_member(member_update.old_chat_member) or not is_member(member_update.new_chat_member):
        return
    added_by = member_update.from_user
    settings.remember_group(
        chat.id, chat.title or str(chat.id),
        added_by=added_by.id if added_by and not added_by.is_bot else None,
    )
    language = settings.language(chat.id)
    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            texts.t(language, 'welcome.dm'),
            url=create_deep_linked_url(context.bot.username, 'ayarlar'),
        ),
        InlineKeyboardButton(texts.t(language, 'welcome.support'), url=SUPPORT_URL),
    ]])
    await context.bot.send_message(
        chat_id=chat.id,
        text=texts.t(language, 'welcome.group'),
        reply_markup=buttons,
    )
