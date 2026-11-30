import datetime as dt
import hashlib
import json
import os
import re
import textwrap
from pathlib import Path
from zoneinfo import ZoneInfo

import xml.etree.ElementTree as ET
import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config/settings.json').read_text(encoding='utf-8'))
FEEDS = json.loads((ROOT / 'config/feeds.json').read_text(encoding='utf-8'))
DATA = ROOT / 'output'
DATA.mkdir(exist_ok=True)
HISTORY = DATA / 'history.json'
DRAFTS = DATA / 'drafts.json'
IST = ZoneInfo('Asia/Kolkata')


def now_ist():
    return dt.datetime.now(IST)


def read_json(path, fallback):
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding='utf-8'))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sanitize(text):
    return re.sub(r'<[^>]+>', ' ', str(text)).replace('&amp;', '&').strip()


def fetch_candidates():
    entries = []
    for feed in FEEDS:
        try:
            response = requests.get(feed['url'], timeout=20, headers={'User-Agent':'ElectronicsRD/1.0'})
            response.raise_for_status()
            root = ET.fromstring(response.content)
            for item in root.findall('.//channel/item')[:12]:
                title = sanitize(item.findtext('title', ''))[:220]
                url = item.findtext('link', '')
                if not title or not url or not url.startswith('https://'):
                    continue
                entries.append({'category': feed['category'], 'title': title,
                    'summary': sanitize(item.findtext('description', ''))[:450], 'url': url,
                    'published': item.findtext('pubDate', 'unknown')})
        except Exception as exc:
            print(f'Feed fetch warning: {type(exc).__name__}: {exc}')
    return entries


def choose_candidate(items, history):
    used = {p.get('story_id') for p in history if p.get('status') in ('published','draft','pending')}
    available = [x for x in items if hashlib.sha256(x['url'].encode()).hexdigest()[:16] not in used]
    if not available:
        return None
    recent = [p for p in history[-15:] if p.get('status') == 'published']
    weights = CONFIG['post_categories']
    counts = {cat: sum(p.get('category') == cat for p in recent) for cat in weights}
    return sorted(available, key=lambda x: (counts[x['category']] / max(1, weights[x['category']]), x['published']))[0]


def generate_post(item, offline=False):
    if offline:
        return {'headline':'WHAT MAKES A PCB RELIABLE?',
            'subtitle':'Five design practices that matter',
            'points':['Solid ground return paths','Correct decoupling placement','Controlled high-speed routing'],
            'caption':'Good PCB design is more than connecting nets. Return paths, decoupling, and routing decisions all affect reliability. Which layout issue have you seen most often?',
            'hashtags':['#PCBDesign','#ElectronicsEngineering','#EmbeddedSystems','#HardwareDesign','#ElectronicsRD']}
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        raise RuntimeError('GEMINI_API_KEY missing. Add it as a GitHub Actions repository secret.')
    model = os.environ.get('GEMINI_MODEL') or CONFIG.get('gemini_model') or 'gemini-2.5-flash-lite'
    prompt = f'''Create one high-quality, truthful Instagram educational post in ENGLISH for @electronics_rd_.
Use ONLY the following RSS headline and snippet as evidence. RSS entries are leads, not proof of detailed specifications.
DO NOT add dates, prices, device specifications, availability, benchmarks, launch claims, or test results unless explicitly stated in the provided evidence.
If the evidence is thin, make an evergreen explainer of the technical concept instead of claiming a new launch.
Write crisp human editorial copy. No fabricated personal testing or reviews. A product review must be called a first-look/overview unless hands-on testing evidence exists.
Return a JSON object only with keys: headline (<=42 chars), subtitle (<=75 chars), points (array of exactly 3 short strings), caption (80-130 words, end with a genuine question), hashtags (array of <=5, relevant, no generic spam).
Source headline: {item['title']}
Source snippet: {item['summary']}
Source link: {item['url']}
Published: {item['published']}
Category: {item['category']}
'''
    # Gemini Developer API (free-tier eligible model; actual quotas depend on account).
    # Authentication is in a header, not in a logged URL or source file.
    api = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    r = requests.post(api,
        headers={'x-goog-api-key': key, 'Content-Type': 'application/json'},
        json={'contents': [{'role':'user','parts':[{'text':prompt}]}],
              'generationConfig':{'temperature':0.4,'responseMimeType':'application/json'}},
        timeout=90)
    if not r.ok:
        # Do not print secret-bearing URLs or request headers.
        try:
            detail = r.json().get('error', {}).get('message', '')
        except ValueError:
            detail = ''
        raise RuntimeError(f'Gemini API HTTP {r.status_code}: {detail[:400]}')
    response = r.json()
    try:
        text_parts = response['candidates'][0]['content']['parts']
        reply = ''.join(x.get('text','') for x in text_parts)
        result = json.loads(reply)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError('Gemini returned no usable JSON post content; inspect model and response status.') from exc
    for field in ('headline','subtitle','points','caption','hashtags'):
        if field not in result:
            raise ValueError(f'Missing AI output field: {field}')
    if len(result['points']) != 3 or not (1 <= len(result['hashtags']) <= 5):
        raise ValueError('Invalid AI output: points/hashtags length')
    return result


def font(size, bold=False):
    options = ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf']
    for path in options:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_width):
    words = str(text).split()
    lines, current = [], ''
    for word in words:
        trial = (current + ' ' + word).strip()
        if draw.textbbox((0,0), trial, font=fnt)[2] <= max_width:
            current = trial
        else:
            if current: lines.append(current)
            current = word
    if current: lines.append(current)
    return lines


def render_image(post, path):
    image = Image.new('RGB', (1080, 1350), '#0b1325')
    d = ImageDraw.Draw(image)
    d.rectangle((0,0,1080,18), fill='#32e6c5')
    d.rounded_rectangle((64,75,1016,170), radius=22, fill='#172841')
    d.text((91,105),'ELECTRONICS RD  /  TECH INSIGHTS', font=font(30,True), fill='#76f7dc')
    hf = font(76, True)
    lines = wrap(d, post['headline'].upper(), hf, 940)
    if len(lines) > 3:
        hf = font(58, True)
        lines = wrap(d, post['headline'].upper(), hf, 940)
    y = 230
    for line in lines[:4]:
        d.text((68,y),line,font=hf,fill='#ffffff')
        y += 94 if len(lines) <= 3 else 76
    y += 25
    for line in wrap(d, post['subtitle'],font(35),900)[:2]:
        d.text((70,y),line,font=font(35),fill='#c4d6ec')
        y += 50
    y = max(620,y+50)
    for i, item in enumerate(post['points'],1):
        d.rounded_rectangle((66,y,1014,y+145),radius=18,fill='#192c47')
        d.text((95,y+35),f'{i:02d}',font=font(49,True),fill='#32e6c5')
        for j,line in enumerate(wrap(d,item,font(31,True),775)[:2]):
            d.text((200,y+35+j*40),line,font=font(31,True),fill='#ffffff')
        y += 166
        if y > 1170: break
    d.text((69,1270),'FOLLOW @ELECTRONICS_RD_  •  LEARN SOMETHING NEW',font=font(24,True),fill='#8ca5c3')
    image.save(path,format='JPEG',quality=92,subsampling=0)


def image_public_url(filename):
    repo = os.environ.get('GITHUB_REPOSITORY','')
    if not repo:
        raise RuntimeError('GITHUB_REPOSITORY not defined for public image hosting')
    if os.environ.get('REPO_IS_PUBLIC') != 'true':
        raise RuntimeError('Public image URL requires a PUBLIC repository; stop to avoid leaking private content')
    # Publish only after commit is pushed to the default branch.
    return f'https://raw.githubusercontent.com/{repo}/main/output/{filename}'


def instagram_publish(image_url, caption):
    token = os.environ.get('INSTAGRAM_ACCESS_TOKEN')
    ig_id = os.environ.get('INSTAGRAM_USER_ID')
    if not token or not ig_id:
        raise RuntimeError('INSTAGRAM_ACCESS_TOKEN or INSTAGRAM_USER_ID missing')
    base = f'https://graph.instagram.com/{os.environ.get("IG_API_VERSION","v25.0")}/{ig_id}'
    create = requests.post(f'{base}/media', data={'image_url':image_url,'caption':caption,'access_token':token},timeout=45)
    if not create.ok:
        try:
            error = create.json().get("error", {})
    
            print("Instagram API Error:")
            print("HTTP Status:", create.status_code)
            print("Message:", str(error.get("message", "Unknown"))[:500])
            print("Error Type:", error.get("type"))
            print("Error Code:", error.get("code"))
            print("Error Subcode:", error.get("error_subcode"))
    
        except ValueError:
            print("Instagram API returned HTTP", create.status_code)

        raise RuntimeError("Instagram media creation failed")

    container_id = create.json()['id']
    # Meta may need time to fetch and process the public image.
    import time
    for _ in range(12):
        check = requests.get(f'https://graph.instagram.com/{os.environ.get("IG_API_VERSION","v25.0")}/{container_id}',
            params={'fields':'status_code','access_token':token},timeout=20)
        check.raise_for_status()
        status = check.json().get('status_code')
        if status == 'FINISHED': break
        if status in ('ERROR','EXPIRED'): raise RuntimeError(f'Meta container state: {status}')
        time.sleep(10)
    else:
        raise RuntimeError('Meta media container not ready; not publishing')
    publish = requests.post(f'{base}/media_publish',data={'creation_id':container_id,'access_token':token},timeout=45)
    publish.raise_for_status()
    return publish.json()['id']
