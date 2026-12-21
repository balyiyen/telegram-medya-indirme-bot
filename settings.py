import json
from pathlib import Path


FILE = Path(__file__).resolve().with_name('.settings.json')
DEFAULT_LANGUAGE = 'tr'
LANGUAGES = ('tr', 'en')


def _load():
    try:
        data = json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'chats': {}}
    if not isinstance(data, dict):
        return {'chats': {}}
    chats = data.get('chats')
    data['chats'] = chats if isinstance(chats, dict) else {}
    return data


def _save(data):
    temporary = FILE.with_name('.settings.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    temporary.replace(FILE)


def language(chat_id):
    entry = _load()['chats'].get(str(chat_id)) or {}
    value = entry.get('language')
    return value if value in LANGUAGES else DEFAULT_LANGUAGE


def set_language(chat_id, language_code):
    if language_code not in LANGUAGES:
        return language(chat_id)
    data = _load()
    entry = data['chats'].setdefault(str(chat_id), {})
    entry['language'] = language_code
    _save(data)
    return language_code


def remember_group(chat_id, title, added_by=None):
    data = _load()
    entry = data['chats'].setdefault(str(chat_id), {})
    entry['title'] = title
    if added_by is not None:
        entry['added_by'] = added_by
    _save(data)


def title(chat_id):
    entry = _load()['chats'].get(str(chat_id)) or {}
    return entry.get('title')


def set_title(chat_id, title):
    data = _load()
    entry = data['chats'].setdefault(str(chat_id), {})
    entry['title'] = title
    _save(data)


def groups_for(user_id):
    """Groups where the bot was added by this user or that they own according to the bot."""
    data = _load()
    return [
        {'id': int(chat_id), 'title': entry.get('title') or str(chat_id)}
        for chat_id, entry in data['chats'].items()
        if chat_id.lstrip('-').isdigit()
        and int(chat_id) < 0
        and entry.get('added_by') == user_id
    ]


def known_groups():
    """Every group/channel the bot has seen, whoever added it."""
    data = _load()
    return [
        {'id': int(chat_id), 'title': entry.get('title') or str(chat_id),
         'added_by': entry.get('added_by')}
        for chat_id, entry in data['chats'].items()
        if chat_id.lstrip('-').isdigit() and int(chat_id) < 0
    ]
