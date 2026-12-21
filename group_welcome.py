from telegram import Chat, ChatMember, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.helpers import create_deep_linked_url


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
    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton('⚙️ DM (Ayarlar)', url=create_deep_linked_url(context.bot.username, 'ayarlar')),
        InlineKeyboardButton('💬 Destek', url='https://t.me/yeb_dbm'),
    ]])
    await context.bot.send_message(
        chat_id=chat.id,
        text='Merhaba! Ben Yeb downloader. Özel sohbete geçmek veya destek almak için aşağıdaki düğmeleri kullanabilirsin.',
        reply_markup=buttons,
    )
