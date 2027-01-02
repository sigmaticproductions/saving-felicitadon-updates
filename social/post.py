#!/usr/bin/env python3
"""Posts the next Saving Felicitadon / Kingdoms post to the Facebook Page and Instagram.
Release announcements in social/release.json go first; then social/queue.json in order,
starting over when every post has gone out. Needs the secret META_PAGE_TOKEN (a Page access token)."""
import json, os, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.abspath(__file__))
REPO_RAW = 'https://raw.githubusercontent.com/sigmaticproductions/saving-felicitadon-updates/main/'
G = 'https://graph.facebook.com/'
TOKEN = os.environ.get('META_PAGE_TOKEN', '').strip()
DRY = os.environ.get('DRY_RUN', '') in ('1', 'true', 'yes')

def api(path, params=None, post=False):
    params = dict(params or {}); params['access_token'] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = G + path + ('' if post else '?' + data.decode())
    req = urllib.request.Request(url, data=data if post else None, method='POST' if post else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError('Meta API error on %s: %s' % (path, e.read().decode()[:500]))

def load(n, d):
    p = os.path.join(ROOT, n)
    return json.load(open(p)) if os.path.exists(p) else d

def main():
    queue, state, rel = load('queue.json', []), load('posted.json', {'done': [], 'log': []}), load('release.json', [])
    item, from_rel = None, False
    if rel: item, from_rel = rel[0], True
    else:
        left = [q for q in queue if q['id'] not in state['done']]
        if not left: state['done'] = []; left = queue  # start the cycle again
        item = left[0] if left else None
    if not item: print('Nothing to post.'); return
    link = item.get('link', '')
    fb_text = item['caption'].replace('{LINK}', link) + ('\n\n' + item['tags'] if item.get('tags') else '')
    ig_text = item['caption'].replace('{LINK}', 'link in bio 👆') + ('\n\n' + item['tags'] if item.get('tags') else '')
    img = REPO_RAW + item['image']
    print('Next post:', item['id'], img)
    if DRY or not TOKEN:
        print('DRY RUN' if DRY else 'META_PAGE_TOKEN is not set yet: nothing was posted.'); print(fb_text); return
    me = api('me', {'fields': 'id,name,instagram_business_account'})
    page, ig = me['id'], (me.get('instagram_business_account') or {}).get('id')
    done = []
    r = api(page + '/photos', {'url': img, 'caption': fb_text}, post=True); done.append('facebook %s' % (r.get('post_id') or r.get('id')))
    if ig:
        c = api(ig + '/media', {'image_url': img, 'caption': ig_text}, post=True)['id']
        for _ in range(30):
            st = api(c, {'fields': 'status_code'}).get('status_code')
            if st == 'FINISHED': break
            if st == 'ERROR': raise SystemExit('Instagram could not process the image.')
            time.sleep(5)
        r2 = api(ig + '/media_publish', {'creation_id': c}, post=True); done.append('instagram %s' % r2.get('id'))
    else: print('No Instagram account is linked to this Page: posted to Facebook only.')
    # Stories: the same post as a full-screen story on Instagram and on the Facebook Page
    st = item.get('story')
    if st:
        simg = REPO_RAW + st
        if ig:
            try:
                c = api(ig + '/media', {'image_url': simg, 'media_type': 'STORIES'}, post=True)['id']
                for _ in range(30):
                    if api(c, {'fields': 'status_code'}).get('status_code') == 'FINISHED': break
                    time.sleep(5)
                done.append('instagram story %s' % api(ig + '/media_publish', {'creation_id': c}, post=True).get('id'))
            except Exception as e: print('Instagram story skipped:', e)
        try:
            ph = api(page + '/photos', {'url': simg, 'published': 'false'}, post=True)['id']
            done.append('facebook story %s' % api(page + '/photo_stories', {'photo_id': ph}, post=True).get('post_id', 'ok'))
        except Exception as e: print('Facebook story skipped:', e)
    if from_rel: rel.pop(0); json.dump(rel, open(os.path.join(ROOT, 'release.json'), 'w'), indent=1, ensure_ascii=False)
    else: state['done'].append(item['id'])
    state['log'] = ([{'t': time.strftime('%Y-%m-%d %H:%M'), 'id': item['id'], 'where': done}] + state.get('log', []))[:60]
    json.dump(state, open(os.path.join(ROOT, 'posted.json'), 'w'), indent=1)
    print('Posted:', ', '.join(done))

if __name__ == '__main__':
    try: main()
    except RuntimeError as e: raise SystemExit(str(e))
