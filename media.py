import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


# Cloud Bot API 50 MB ile sınırlı; yerel Bot API sunucusunda 2000 MB'a kadar gönderilebilir.
UPLOAD_LIMIT = int(os.getenv('YEB_UPLOAD_LIMIT', '50000000'))
AUDIO_RATE = 16_000
SOURCES = {
    'youtube.com': '(?i).*youtube.*',
    'youtu.be': '(?i).*youtube.*',
    'instagram.com': '(?i).*instagram.*',
    'tiktok.com': '(?i).*tiktok.*',
    'x.com': '(?i).*twitter.*',
    'twitter.com': '(?i).*twitter.*',
    'facebook.com': '(?i).*facebook.*',
    'fb.watch': '(?i).*facebook.*',
    'video.blender.org': '(?i).*peertube.*',
}


class MediaError(Exception):
    pass


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# Bağlantı -> (başlık, açıklama); gönderim açıklamasında kullanılır.
DETAILS = {}
# Instagram gönderi -> [(uzantı, medya_url)] (çerezsiz herkese açık GraphQL'den).
INSTAGRAM_PHOTOS = {}
INSTAGRAM_POST = re.compile(r'instagram\.com/(?:[^/]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)', re.IGNORECASE)
# TikTok fotoğraf gönderisi (kanonik URL) -> {"images": [[url, ...], ...], "music": url, "desc": metin}
TIKTOK_DATA = {}
_IG_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
_BROWSER_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
               '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')


def _instagram_pk(shortcode):
    number = 0
    for char in shortcode:
        number = number * 64 + _IG_ALPHABET.index(char)
    return number


def _instagram_graphql(shortcode):
    from curl_cffi import requests as browser_requests
    session = browser_requests.Session(impersonate='chrome', timeout=25)
    home = session.get('https://www.instagram.com/')
    if home.status_code != 200:
        return {}
    lsd = None
    match = re.search(r'\["LSD",\[\],\{"token":"([^"]+)"', home.text)
    if match:
        lsd = match.group(1)
    match = re.search(r'<script\b[^>]*\bid="__eqmc"[^>]*>(\{.+?\})</script>', home.text)
    if match:
        try:
            lsd = json.loads(match.group(1)).get('l') or lsd
        except ValueError:
            pass
    csrf = session.cookies.get('csrftoken') or ''
    response = session.post(
        'https://www.instagram.com/api/graphql',
        headers={
            'X-IG-App-ID': '936619743392459',
            'X-ASBD-ID': '359341',
            'X-FB-LSD': lsd or '',
            'X-CSRFToken': csrf,
            'X-FB-Friendly-Name': 'PolarisLoggedOutDesktopWWWPostRootContentQuery',
            'X-Requested-With': 'XMLHttpRequest',
            'Origin': 'https://www.instagram.com',
            'Referer': f'https://www.instagram.com/p/{shortcode}/',
        },
        data={
            'lsd': lsd or '',
            'fb_api_caller_class': 'RelayModern',
            'fb_api_req_friendly_name': 'PolarisLoggedOutDesktopWWWPostRootContentQuery',
            'server_timestamps': 'true',
            'variables': json.dumps({'media_id': str(_instagram_pk(shortcode))}, separators=(',', ':')),
            'doc_id': '27130156389949648',
        },
    )
    if response.status_code != 200:
        return {}
    try:
        payload = response.json()
    except ValueError:
        return {}
    media = (payload.get('data') or {}).get('xig_polaris_media') or {}
    return media.get('if_not_gated_logged_out') or {}


def _instagram_items(info):
    nodes = info.get('carousel_media') or [info]
    items = []
    for node in nodes:
        videos = node.get('video_versions') or []
        if videos:
            items.append(('mp4', videos[0].get('url')))
            continue
        candidates = (node.get('image_versions2') or {}).get('candidates') or []
        if candidates:
            items.append(('jpg', candidates[0].get('url')))
    return [(ext, url) for ext, url in items if url][:GALLERY_LIMIT]


async def _instagram_photos_for(url, match):
    try:
        info = await asyncio.to_thread(_instagram_graphql, match.group(1))
    except Exception:
        return None
    if not info or info.get('media_type') == 2:
        return None
    items = _instagram_items(info)
    if not items or not any(ext == 'jpg' for ext, _ in items):
        return None
    if len(INSTAGRAM_PHOTOS) > 200:
        INSTAGRAM_PHOTOS.clear()
    INSTAGRAM_PHOTOS[url] = items
    if len(items) > 1:
        label = f'📷 {len(items)} fotoğraf'
    else:
        label = '📷 Fotoğraf'
    return label, [Quality(label, '', None, True, kind='photos', count=len(items))]


async def download_instagram_photos(url, directory):
    import httpx
    items = INSTAGRAM_PHOTOS.get(url) or []
    if not items:
        raise MediaError('Fotoğraflar indirilemedi.')
    paths = []
    async with httpx.AsyncClient(timeout=60, follow_redirects=True,
                                 headers={'User-Agent': _BROWSER_UA}) as client:
        for index, (extension, link) in enumerate(items[:GALLERY_LIMIT], 1):
            response = await client.get(link)
            response.raise_for_status()
            if len(response.content) > UPLOAD_LIMIT:
                raise MediaError('Fotoğraf Telegram boyut sınırını aştı.')
            path = directory / f'foto_{index:03d}.{extension}'
            path.write_bytes(response.content)
            paths.append(path)
    return paths


@dataclass(frozen=True)
class Quality:
    label: str
    selector: str
    size: int | None
    estimated: bool = False
    streams: int = 1
    mp3: bool = False
    kind: str = 'video'
    count: int = 0


def source_for(url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        if (parts.scheme != 'https' or parts.username is not None
                or parts.password is not None or parts.port not in (None, 443)):
            return None
    except ValueError:
        return None
    for domain, extractor in SOURCES.items():
        if host == domain or host.endswith('.' + domain):
            return extractor
    return None


def file_size(fmt, duration):
    if fmt.get('filesize'):
        return fmt['filesize'], False
    if fmt.get('filesize_approx'):
        return fmt['filesize_approx'], True
    if duration and fmt.get('tbr'):
        return round(duration * fmt['tbr'] * 125), True
    return None, False


def qualities(info):
    if info.get('live_status') in ('is_live', 'is_upcoming'):
        raise MediaError('Canlı yayın indirme bu sürümde desteklenmiyor.')
    duration = info.get('duration')
    formats = [fmt for fmt in reversed(info.get('formats') or [info])
               if re.fullmatch(r'[a-zA-Z0-9._-]+', fmt.get('format_id') or '')]
    audio_only = [fmt for fmt in formats if fmt.get('vcodec') == 'none'
                  and fmt.get('acodec') not in (None, 'none')]
    aac = next((fmt for fmt in audio_only if fmt.get('ext') == 'm4a'), None)
    video = {}
    for fmt in formats:
        if fmt.get('vcodec') == 'images' or fmt.get('ext') == 'mhtml':
            continue
        if fmt.get('vcodec') == 'none':
            continue
        if not (fmt.get('height') or fmt.get('width')):
            # X/Twitter GIF-video gibi boyut bilgisi gelmeyen biçimleri atma; jenerik "Video" olarak sun.
            if fmt.get('ext') not in VIDEO_EXTENSIONS and not fmt.get('vcodec'):
                continue
        dimensions = [fmt[key] for key in ('width', 'height') if fmt.get(key)]
        resolution = min(dimensions, default=0)
        size, estimated = file_size(fmt, duration)
        selector = fmt['format_id']
        streams = 1
        if fmt.get('acodec') == 'none' and (aac or audio_only):
            audio = aac if fmt.get('ext') == 'mp4' and aac else audio_only[0]
            audio_size, audio_estimate = file_size(audio, duration)
            size = size + audio_size if size and audio_size else None
            estimated |= audio_estimate
            selector += '+' + audio['format_id']
            streams = 2
        elif fmt.get('acodec') == 'none':
            continue
        if size and size > UPLOAD_LIMIT:
            continue
        h264 = fmt.get('vcodec') in ('avc1', 'h264')
        playable = fmt.get('ext') == 'mp4' and fmt.get('vcodec') not in ('h265', 'hevc')
        rank = (h264, playable, not estimated and size is not None, size is not None)
        if resolution not in video or rank > video[resolution][0]:
            label = f'{resolution}p' if resolution else 'Video'
            video[resolution] = (rank, Quality(label, selector, size, estimated, streams))

    options = [video[height][1] for height in sorted(video, reverse=True)[:8]]
    if video or audio_only:
        has_audio = bool(audio_only) or any(
            fmt.get('acodec') not in (None, 'none') for fmt in formats
        )
        if not has_audio and info.get('extractor') in ('twitter', 'twitter:card'):
            # X/Twitter GIF'leri (/tweet_video/) sessizdir; MP3 seçeneği sunma.
            video_formats = [fmt for fmt in formats if fmt.get('ext') in VIDEO_EXTENSIONS]
            has_audio = not video_formats or any(
                '/tweet_video/' not in (fmt.get('url') or '') for fmt in video_formats
            )
        elif not has_audio:
            # Codec bilgisi olmayan kaynaklarda ses olabilir; MP3 seçeneğini koru.
            has_audio = True
        if has_audio:
            mp3_size = round(duration * AUDIO_RATE) if duration else None
            if mp3_size is None or mp3_size <= UPLOAD_LIMIT:
                options.append(Quality('MP3 (128 kbps)', 'ba/b[height<=360]/b', mp3_size, True, mp3=True))
    return options


async def run_ytdlp(url, *args, on_progress=None):
    extractor = source_for(url)
    if not extractor:
        raise MediaError('Bu bağlantı adresi desteklenmiyor.')
    env = os.environ.copy()
    for name in ('TELEGRAM_BOT_TOKEN', 'FASTSAVER_API_KEY'):
        env.pop(name, None)
    env['PYTHONIOENCODING'] = 'utf-8'
    process = await asyncio.create_subprocess_exec(
        sys.executable, '-m', 'yt_dlp', '--ignore-config', '--no-playlist',
        '--playlist-items', '1', '--use-extractors', extractor,
        '--socket-timeout', '15', '--extractor-retries', '1', '--retries', '1',
        '--js-runtimes', 'node', '--match-filters', '!is_live', *args, '--', url,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        limit=16 * 1024 * 1024, env=env,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
    )
    output = []
    try:
        async for raw in process.stdout:
            line = raw.decode('utf-8', errors='replace').strip()
            if line.startswith('PROGRESS:'):
                if on_progress:
                    parts = line.split(':', 6)
                    if len(parts) == 7:
                        _, stream, percent_text, done_text, total_text, estimate_text, speed_text = parts
                        match = re.search(r'(\d+(?:\.\d+)?)%', percent_text)
                        percent = float(match[1]) if match else 0.0
                        done = _number(done_text)
                        total = _number(total_text) or _number(estimate_text)
                        speed = _number(speed_text)
                        await on_progress(stream, percent, done, total, speed)
            elif line:
                output.append(line)
        if await process.wait() != 0:
            raise MediaError('Medya alınamadı. Bağlantı herkese açık olmayabilir veya site indirmeyi engelliyor olabilir.')
        return output
    finally:
        if process.returncode is None:
            if os.name == 'nt':
                killer = await asyncio.create_subprocess_exec(
                    'taskkill.exe', '/PID', str(process.pid), '/T', '/F',
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                await killer.wait()
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            await process.communicate()


def has_media_formats(info):
    for fmt in info.get('formats') or [info]:
        if fmt.get('vcodec') == 'images' or fmt.get('ext') == 'mhtml':
            continue
        if (fmt.get('ext') in VIDEO_EXTENSIONS
                or fmt.get('vcodec') not in (None, '', 'none')
                or fmt.get('acodec') not in (None, '', 'none')):
            return True
    return False


async def inspect(url):
    photos_first = bool(TIKTOK_PHOTO.search(url))
    instagram = INSTAGRAM_POST.search(url)
    if instagram:
        direct = await _instagram_photos_for(url, instagram)
        if direct:
            return direct
    try:
        async with asyncio.timeout(60):
            lines = await run_ytdlp(url, '--dump-json')
    except MediaError:
        if gallery_supported(url):
            return await inspect_photos(url)
        raise
    if not lines:
        if gallery_supported(url):
            return await inspect_photos(url)
        raise MediaError('Bağlantıda indirilebilir içerik bulunamadı.')
    try:
        info = json.loads(lines[0])
    except ValueError as error:
        raise MediaError('Bağlantı çözümlenemedi.') from error
    if photos_first or info.get('_type') == 'playlist' or info.get('entries'):
        return await inspect_photos(url)
    options = qualities(info)
    # Sadece gerçekten video/ses biçimi yoksa fotoğraf galerisine düş; kalite elenince
    # (boyut sınırı vb.) videoyu yanlışlıkla fotoğraf olarak sınıflandırma.
    if not options and not has_media_formats(info) and gallery_supported(url):
        return await inspect_photos(url)
    title = info.get('title') or 'Medya'
    DETAILS[url] = (title, (info.get('description') or '').strip())
    return title, options


def _is_tiktok(url):
    try:
        host = urlsplit(url).hostname or ''
    except ValueError:
        return False
    return host == 'tiktok.com' or host.endswith('.tiktok.com')


TIKTOK_SHORT_HOSTS = ('vt.tiktok.com', 'vm.tiktok.com', 'vt.tiktokv.com')
RESOLVED = {}


async def resolve_url(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not _is_tiktok(url):
        return url
    host = (parts.hostname or '').lower()
    if host not in TIKTOK_SHORT_HOSTS and not parts.path.startswith('/t/'):
        return url
    if url in RESOLVED:
        return RESOLVED[url]
    target = url
    try:
        import httpx
        current = url
        async with httpx.AsyncClient(
            follow_redirects=False, timeout=20, headers={'User-Agent': _BROWSER_UA},
        ) as client:
            for _ in range(5):
                response = await client.get(current)
                location = response.headers.get('location')
                if response.status_code in (301, 302, 303, 307, 308) and location:
                    current = str(response.url.join(location))
                    continue
                final = urlsplit(str(response.url))
                if final.hostname and final.path:
                    target = f'{final.scheme}://{final.netloc}{final.path}'
                break
    except Exception:
        target = url
    if target != url:
        RESOLVED[url] = target
    return target


def _find_tiktok_post(node):
    if isinstance(node, dict):
        if 'music' in node and 'imagePost' in node:
            return node
        for value in node.values():
            found = _find_tiktok_post(value)
            if found is not None:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_tiktok_post(value)
            if found is not None:
                return found
    return None


async def _tiktok_photo_info(url):
    try:
        async with asyncio.timeout(60):
            text = await run_gallery(url, '-j', '--range', '1-1')
        data = json.loads(text)
    except (MediaError, TimeoutError, ValueError):
        return None
    return _find_tiktok_post(data)


def _tiktok_media(post):
    images = []
    for item in (post.get('imagePost') or {}).get('images') or []:
        urls = [
            url for url in ((item.get('imageURL') or {}).get('urlList') or [])
            if isinstance(url, str) and url.startswith('http')
        ]
        if urls:
            images.append(urls)
    if not images:
        return None
    music = (post.get('music') or {}).get('playUrl')
    if not isinstance(music, str) or not music.startswith('http'):
        music = None
    return {'images': images, 'music': music, 'desc': (post.get('desc') or '').strip()}


async def _tiktok_data(url):
    target = await resolve_url(url)
    data = TIKTOK_DATA.get(target)
    if data is None:
        post = await _tiktok_photo_info(target)
        data = _tiktok_media(post) if post else None
        if data is not None:
            TIKTOK_DATA[target] = data
    return target, data


def _fetch_music(url, destination):
    from curl_cffi import requests as browser_requests
    session = browser_requests.Session(impersonate='chrome', timeout=30)
    try:
        response = session.get(url, headers={'Referer': 'https://www.tiktok.com/'})
        if response.status_code != 200 or not response.content:
            raise MediaError('Videonun şarkısı indirilemedi.')
        destination.write_bytes(response.content)
    finally:
        session.close()


async def _fetch_tiktok_images(data, directory, count):
    selected = data['images'][:count]
    if not selected:
        raise MediaError('Fotoğraflar indirilemedi.')
    import httpx
    headers = {'User-Agent': _BROWSER_UA, 'Referer': 'https://www.tiktok.com/'}
    created = []

    async def fetch(client, index, candidates):
        for image_url in candidates:
            try:
                response = await client.get(image_url)
            except httpx.HTTPError:
                continue
            if response.status_code != 200 or not response.content:
                continue
            content_type = (response.headers.get('content-type') or '').lower()
            suffix = '.png' if 'png' in content_type else '.webp' if 'webp' in content_type else '.jpg'
            path = directory / f'foto_{index:03d}{suffix}'
            path.write_bytes(response.content)
            created.append(path)
            return path
        raise MediaError('Fotoğraflar indirilemedi.')

    async with httpx.AsyncClient(timeout=30, headers=headers, follow_redirects=True) as client:
        results = await asyncio.gather(*(
            fetch(client, index, candidates)
            for index, candidates in enumerate(selected, 1)
        ), return_exceptions=True)
    paths = [result for result in results if isinstance(result, Path)]
    if len(paths) != len(selected):
        for path in created:
            try:
                path.unlink()
            except OSError:
                pass
        raise MediaError('Fotoğraflar indirilemedi.')
    for path in paths:
        if path.stat().st_size > UPLOAD_LIMIT:
            raise MediaError('Fotoğraf Telegram boyut sınırını aştı.')
    return sorted(paths)


async def inspect_photos(url):
    target = await resolve_url(url)
    if _is_tiktok(target):
        _, data = await _tiktok_data(target)
        if data:
            if data['desc']:
                DETAILS[url] = ('', data['desc'])
            else:
                DETAILS.pop(url, None)
            total = len(data['images'])
            count = min(total, GALLERY_LIMIT)
            label = f'📷 {count} fotoğraf' if count > 1 else '📷 Fotoğraf'
            options = [Quality(label, '', None, True, kind='photos', count=count)]
            if data['music']:
                options.append(Quality('🎬 Video', '', None, True, kind='slideshow', count=total))
            return label, options
    scratch = Path(tempfile.mkdtemp(prefix='yeb-inspect-'))
    try:
        async with asyncio.timeout(60):
            text = await run_gallery(
                target, '-D', str(scratch), '-N', '{extension}', '--range', f'1-{GALLERY_LIMIT}',
            )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    extensions = [line.strip().lower().lstrip('.') for line in text.splitlines() if line.strip()]
    images = [ext for ext in extensions if f'.{ext}' in IMAGE_EXTENSIONS]
    videos = [ext for ext in extensions if ext in VIDEO_EXTENSIONS]
    if not images:
        if videos:
            raise MediaError('Bu bağlantı video içeriyor; video olarak çözümlenemedi.')
        raise MediaError('Bağlantıda indirilebilir içerik bulunamadı.')
    count = min(len(images), GALLERY_LIMIT)
    if count > 1:
        label = f'📷 {count} fotoğraf'
    else:
        label = '📷 Fotoğraf'
    options = [Quality(label, '', None, True, kind='photos', count=count)]
    if any(f'.{ext}' in AUDIO_EXTENSIONS for ext in extensions):
        options.append(Quality('🎬 Video', '', None, True, kind='slideshow', count=count))
    return label, options


async def download(url, quality, directory, on_progress):
    if quality.kind == 'photos' and url in INSTAGRAM_PHOTOS:
        return await download_instagram_photos(url, directory)
    if quality.kind == 'photos':
        return await download_photos(url, directory, quality.count or GALLERY_LIMIT)
    if quality.kind == 'slideshow':
        return await download_slideshow(url, directory, quality.count or GALLERY_LIMIT)
    postprocess = ('-x', '--audio-format', 'mp3', '--audio-quality', '128K') if quality.mp3 else ()
    async with asyncio.timeout(600):
        lines = await run_ytdlp(
            url, '--format', quality.selector, '--max-filesize', str(UPLOAD_LIMIT),
            '--windows-filenames', '-o', str(directory / '%(title).80B.%(ext)s'),
            '--print', 'after_move:filepath', '--newline', '--progress', '--progress-delta', '1',
            '--concurrent-fragments', '8', '--http-chunk-size', '10M',
            '--progress-template',
            'download:PROGRESS:%(info.format_id)s:%(progress._percent_str)s:'
            '%(progress.downloaded_bytes)s:%(progress.total_bytes)s:'
            '%(progress.total_bytes_estimate)s:%(progress.speed)s',
            *postprocess, on_progress=on_progress,
        )
    if not lines:
        raise MediaError('Dosya indirilemedi veya Telegram boyut sınırını aşıyor.')
    path = Path(lines[-1]).resolve()
    if path.parent != directory.resolve() or not path.is_file():
        raise MediaError('İndirilen dosya bulunamadı.')
    if path.stat().st_size > UPLOAD_LIMIT:
        raise MediaError('Dosya Telegram boyut sınırını aştı. Daha düşük kaliteyi dene.')
    return path


GALLERY_SOURCES = ('instagram.com', 'x.com', 'twitter.com', 'facebook.com', 'tiktok.com')
VIDEO_EXTENSIONS = ('mp4', 'mov', 'webm', 'mkv', 'm4v', '3gp', 'avi', 'flv', 'ts')
GALLERY_LIMIT = 10
# TikTok fotoğraf (photo/slideshow) gönderileri: yt-dlp yalnızca videoyu çözer, fotoğrafları gallery-dl alır.
TIKTOK_PHOTO = re.compile(r'tiktok\.com/(?:@[^/]+/)?photo/', re.IGNORECASE)
GALLERY_FILTER = "extension in ('jpg', 'jpeg', 'png', 'webp', 'mp4', 'mov', 'webm')"
IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.webp')
AUDIO_EXTENSIONS = ('.mp3', '.m4a', '.aac', '.opus', '.wav', '.ogg')
SLIDESHOW_FILTER = (
    "extension in ('jpg', 'jpeg', 'png', 'webp', 'mp4', 'mov', 'webm', "
    "'mp3', 'm4a', 'aac', 'opus', 'wav', 'ogg')"
)


def gallery_supported(url):
    try:
        host = urlsplit(url).hostname or ''
    except ValueError:
        return False
    return any(host == domain or host.endswith('.' + domain) for domain in GALLERY_SOURCES)


async def run_gallery(url, *args):
    env = os.environ.copy()
    for name in ('TELEGRAM_BOT_TOKEN', 'FASTSAVER_API_KEY'):
        env.pop(name, None)
    env['PYTHONIOENCODING'] = 'utf-8'
    process = await asyncio.create_subprocess_exec(
        sys.executable, '-m', 'gallery_dl', '--config-ignore', '-q', *args, '--', url,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        limit=8 * 1024 * 1024, env=env,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
    )
    try:
        output, _ = await process.communicate()
    finally:
        if process.returncode is None:
            process.kill()
            await process.communicate()
    text = output.decode('utf-8', errors='replace')
    if process.returncode != 0:
        raise MediaError('Bu gönderideki fotoğraflara erişilemedi.')
    return text


async def download_photos(url, directory, count=GALLERY_LIMIT):
    target = await resolve_url(url)
    if _is_tiktok(target):
        _, data = await _tiktok_data(target)
        if data and data['images']:
            try:
                return await _fetch_tiktok_images(data, directory, count)
            except MediaError:
                pass
    async with asyncio.timeout(600):
        await run_gallery(
            target, '-D', str(directory), '--filter', GALLERY_FILTER, '--range', f'1-{count}',
            '--windows-filenames', '-f', 'foto_{num:03d}.{extension}',
        )
    paths = sorted(
        (item for item in directory.iterdir() if item.is_file()),
        key=lambda item: item.name,
    )
    if not paths:
        raise MediaError('Fotoğraflar indirilemedi.')
    for path in paths:
        if path.stat().st_size > UPLOAD_LIMIT:
            raise MediaError('Fotoğraf Telegram boyut sınırını aştı.')
    return paths


def _no_window():
    return subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


async def run_command(*args, timeout=600):
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        creationflags=_no_window(),
    )
    try:
        output, _ = await asyncio.wait_for(process.communicate(), timeout)
    except (TimeoutError, asyncio.TimeoutError):
        if os.name == 'nt':
            killer = await asyncio.create_subprocess_exec(
                'taskkill.exe', '/PID', str(process.pid), '/T', '/F',
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                creationflags=_no_window(),
            )
            await killer.wait()
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.communicate()
        raise
    return process.returncode, output.decode('utf-8', errors='replace')


async def audio_duration(path):
    ffprobe = shutil.which('ffprobe')
    if not ffprobe:
        return 0.0
    try:
        code, output = await run_command(
            ffprobe, '-v', 'error', '-show_entries', 'format=duration',
            '-of', 'default=nw=1:nk=1', str(path), timeout=30,
        )
    except TimeoutError:
        return 0.0
    if code != 0:
        return 0.0
    try:
        return max(1.0, float(output.strip()))
    except ValueError:
        return 0.0


async def build_slideshow_video(images, audio, output):
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise MediaError('Müzikli video için FFmpeg bulunamadı.')
    duration = await audio_duration(audio)
    per_image = duration / len(images) if duration else 3.0
    # Sabit fotoğraflardan oluşan slayt için 15 fps / 960 px yeterli ve çok daha hızlı.
    fps = 15
    args = [ffmpeg, '-y', '-hide_banner', '-loglevel', 'error']
    for image in images:
        args += ['-loop', '1', '-framerate', str(fps), '-t', f'{per_image:.3f}', '-i', str(image)]
    args += ['-i', str(audio)]
    chains = [
        f'[{index}:v]scale=960:960:force_original_aspect_ratio=decrease:'
        f'force_divisible_by=2,setsar=1,fps={fps},format=yuv420p[v{index}]'
        for index in range(len(images))
    ]
    if len(images) == 1:
        video_label = '[v0]'
    else:
        inputs = ''.join(f'[v{index}]' for index in range(len(images)))
        chains.append(f'{inputs}concat=n={len(images)}:v=1:a=0[v]')
        video_label = '[v]'
    args += [
        '-filter_complex', ';'.join(chains),
        '-map', video_label, '-map', f'{len(images)}:a',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-tune', 'stillimage',
        '-c:a', 'aac', '-b:a', '128k', '-shortest',
        '-movflags', '+faststart', str(output),
    ]
    try:
        code, _ = await run_command(*args, timeout=600)
    except TimeoutError as error:
        raise MediaError('Müzikli video oluşturma zaman aşımına uğradı.') from error
    if code != 0 or not output.is_file() or output.stat().st_size == 0:
        raise MediaError('Müzikli video oluşturulamadı.')


async def download_slideshow(url, directory, count=GALLERY_LIMIT):
    target = await resolve_url(url)
    data = None
    if _is_tiktok(target):
        _, data = await _tiktok_data(target)
    async with asyncio.timeout(900):
        images = []
        audios = []
        if data and data['images'] and data.get('music'):
            audio = directory / 'muzik.mp3'
            try:
                images = await _fetch_tiktok_images(data, directory, count)
                await asyncio.to_thread(_fetch_music, data['music'], audio)
                audios = [audio]
            except Exception:
                for path in images:
                    try:
                        path.unlink()
                    except OSError:
                        pass
                try:
                    audio.unlink()
                except OSError:
                    pass
                images = []
                audios = []
        if not images:
            await run_gallery(
                target, '-D', str(directory), '--filter', SLIDESHOW_FILTER,
                '--windows-filenames', '-f', 'foto_{num:03d}.{extension}',
            )
            files = sorted(
                (item for item in directory.iterdir() if item.is_file()),
                key=lambda item: item.name,
            )
            images = [p for p in files if p.suffix.lower() in IMAGE_EXTENSIONS][:count]
            audios = [p for p in files if p.suffix.lower() in AUDIO_EXTENSIONS]
            if not images:
                raise MediaError('Fotoğraflar indirilemedi.')
            if not audios and data and data.get('music'):
                audio = directory / 'muzik.mp3'
                await asyncio.to_thread(_fetch_music, data['music'], audio)
                audios = [audio]
        if not audios:
            raise MediaError('Videonun şarkısı indirilemedi.')
        for path in images:
            if path.stat().st_size > UPLOAD_LIMIT:
                raise MediaError('Fotoğraf Telegram boyut sınırını aştı.')
        output = directory / 'muzikli_video.mp4'
        await build_slideshow_video(images, audios[0], output)
    if output.stat().st_size > UPLOAD_LIMIT:
        raise MediaError('Müzikli video Telegram boyut sınırını aştı.')
    return output

