import argparse
import datetime as dt
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path
from .core import (ROOT,DATA,HISTORY,DRAFTS,CONFIG,IST,now_ist,read_json,save_json,
                   fetch_candidates,choose_candidate,generate_post,render_image,image_public_url,instagram_publish)


def sync_output():
    # GitHub Actions checks out with persist-credentials and contents:write.
    subprocess.run(['git','config','user.name','github-actions[bot]'],cwd=ROOT,check=True)
    subprocess.run(['git','config','user.email','41898282+github-actions[bot]@users.noreply.github.com'],cwd=ROOT,check=True)
    subprocess.run(['git','add','output/'],cwd=ROOT,check=True)
    proc = subprocess.run(['git','diff','--cached','--quiet'],cwd=ROOT)
    if proc.returncode == 0: return
    subprocess.run(['git','commit','-m','Update Electronics RD post assets and state'],cwd=ROOT,check=True)
    subprocess.run(['git','push'],cwd=ROOT,check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--offline-demo',action='store_true')
    p.add_argument('--publish-ready',action='store_true',help='Publish one already-approved draft')
    p.add_argument('--weekly',action='store_true')
    args = p.parse_args()
    history = read_json(HISTORY,[])
    drafts = read_json(DRAFTS,[])
    if args.weekly:
        today = now_ist()
        recent = [p for p in history if (today-dt.datetime.fromisoformat(p['created_at'])).days <= 7]
        weekly = {'generated_at':today.isoformat(), 'published':sum(p.get('status')=='published' for p in recent),
                  'drafts':sum(p.get('status')!='published' for p in recent),
                  'categories':{c:sum(p.get('category')==c for p in recent) for c in CONFIG['post_categories']},
                  'note':'Post counts only; follower growth/reach/engagement require a separate Insights integration. No automatic performance claims.'}
        save_json(DATA/'weekly_report.json',weekly)
        print(weekly)
        return
    if args.publish_ready:
        approved = next((x for x in drafts if x.get('status')=='approved'),None)
        if not approved:
            print('No manually approved draft found; no post published')
            return
        if os.environ.get('AUTO_PUBLISH')!='true':
            print('Publishing blocked: set AUTO_PUBLISH=true in GitHub configuration')
            return
        url = image_public_url(approved['image'])
        text = approved['caption']+'\n\n'+' '.join(approved['hashtags'])
        media_id = instagram_publish(url,text)
        approved.update(status='published',published_at=now_ist().isoformat(),media_id=media_id)
        save_json(DRAFTS,drafts)
        history.append(dict(approved))
        save_json(HISTORY,history)
        sync_output()
        print('Published',media_id)
        return
    candidates = [] if args.offline_demo else fetch_candidates()
    item = choose_candidate(candidates, history) if candidates else None
    if not item and not args.offline_demo:
        print('No new reliable RSS candidate; skipped rather than inventing news')
        return
    if args.offline_demo:
        item = {'category':'engineering_facts_and_pcb','title':'PCB design evergreen educational demonstration',
                'url':'https://example.org/demo-only','summary':'offline demonstration','published':'example'}
    story_id = hashlib.sha256(item['url'].encode()).hexdigest()[:16]
    if story_id in [x.get('story_id') for x in drafts]:
        print('Duplicate story already drafted, skipping')
        return
    post = generate_post(item,offline=args.offline_demo)
    name = f'post_{now_ist().strftime("%Y%m%d_%H%M%S")}_{story_id}.jpg'
    render_image(post,DATA/name)
    draft = {'story_id':story_id,'category':item['category'],'source_title':item['title'],
             'source_url':item['url'],'created_at':now_ist().isoformat(), 'status':'pending',
             'image':name,'caption':post['caption'],'hashtags':post['hashtags'],
             'headline':post['headline']}
    drafts.append(draft)
    save_json(DRAFTS,drafts)
    history.append(dict(draft, status='draft'))
    save_json(HISTORY,history)
    print('Draft created:',name)
    # Commit/push draft first; Meta requires a publicly accessible URL.
    if os.environ.get('GITHUB_ACTIONS')=='true':
        sync_output()
    if args.offline_demo:
        print('Offline demo complete: no network publishing')
        return
    # Safeguards: explicit double opt-in. Review mode is the default.
    if CONFIG['approval_mode'] != 'auto' or not CONFIG['auto_publish_enabled'] or os.environ.get('AUTO_PUBLISH') != 'true':
        print('Review-only mode: draft saved; no publishing')
        return
    public_url = image_public_url(name)
    caption = post['caption']+'\n\n'+' '.join(post['hashtags'])
    time.sleep(15)
    media_id = instagram_publish(public_url,caption)
    draft.update(status='published',published_at=now_ist().isoformat(),media_id=media_id)
    history[-1].update(status='published',published_at=draft['published_at'],media_id=media_id)
    save_json(DRAFTS,drafts)
    save_json(HISTORY,history)
    if os.environ.get('GITHUB_ACTIONS')=='true':
        sync_output()
    print('Published',media_id)

if __name__=='__main__':
    main()
