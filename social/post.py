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

def http_json(url, data=None, headers=None, method=None):
    h = dict(headers or {})
    if isinstance(data, (dict, list)): data = json.dumps(data).encode(); h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=h, method=method or ('POST' if data is not None else 'GET'))
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e: raise RuntimeError('%s: %s' % (url, e.read().decode()[:400]))

def short_text(item, limit):
    # the hook line, the link and a few tags, within the network's length limit
    first = item['caption'].split('\n')[0].strip()
    link = item.get('link', '')
    tags = ' '.join(item.get('tags', '').split()[:4])
    for t in (first + '\n\n' + link + '\n\n' + tags, first + '\n\n' + link):
        if len(t) <= limit: return t, link
    return (first[:limit - len(link) - 4] + '…\n\n' + link), link

def post_bluesky(item, path):
    hdl, pw = os.environ.get('BSKY_HANDLE', '').strip(), os.environ.get('BSKY_APP_PASSWORD', '').strip()
    if not hdl or not pw: return None
    pds = 'https://bsky.social/xrpc/'
    ses = http_json(pds + 'com.atproto.server.createSession', {'identifier': hdl, 'password': pw})
    auth = {'Authorization': 'Bearer ' + ses['accessJwt']}
    blob = http_json(pds + 'com.atproto.repo.uploadBlob', open(path, 'rb').read(), dict(auth, **{'Content-Type': 'image/jpeg'}))['blob']
    text, link = short_text(item, 290)
    b = text.encode('utf-8'); i = b.find(link.encode('utf-8')) if link else -1
    rec = {'$type': 'app.bsky.feed.post', 'text': text, 'createdAt': time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime()),
           'embed': {'$type': 'app.bsky.embed.images', 'images': [{'image': blob, 'alt': item['caption'].split('\n')[0][:300], 'aspectRatio': {'width': 1080, 'height': 1350}}]}}
    if i >= 0: rec['facets'] = [{'index': {'byteStart': i, 'byteEnd': i + len(link.encode('utf-8'))}, 'features': [{'$type': 'app.bsky.richtext.facet#link', 'uri': link}]}]
    for tg in [w for w in text.split() if w.startswith('#')]:
        j = b.find(tg.encode('utf-8'))
        if j >= 0: rec.setdefault('facets', []).append({'index': {'byteStart': j, 'byteEnd': j + len(tg.encode('utf-8'))}, 'features': [{'$type': 'app.bsky.richtext.facet#tag', 'tag': tg[1:]}]})
    r = http_json(pds + 'com.atproto.repo.createRecord', {'repo': ses['did'], 'collection': 'app.bsky.feed.post', 'record': rec}, auth)
    return 'bluesky ' + r.get('uri', 'ok')

def post_mastodon(item, path):
    inst, tok = os.environ.get('MASTODON_INSTANCE', '').strip().rstrip('/'), os.environ.get('MASTODON_TOKEN', '').strip()
    if not inst or not tok: return None
    if not inst.startswith('http'): inst = 'https://' + inst
    auth = {'Authorization': 'Bearer ' + tok}
    bd = 'sigmatic' + str(int(time.time()))
    body = ('--%s\r\nContent-Disposition: form-data; name="file"; filename="post.jpg"\r\nContent-Type: image/jpeg\r\n\r\n' % bd).encode() + open(path, 'rb').read() + ('\r\n--%s\r\nContent-Disposition: form-data; name="description"\r\n\r\n%s\r\n--%s--\r\n' % (bd, item['caption'].split('\n')[0][:400], bd)).encode()
    m = http_json(inst + '/api/v2/media', body, dict(auth, **{'Content-Type': 'multipart/form-data; boundary=' + bd}))
    for _ in range(20):
        if m.get('url'): break
        time.sleep(3); m = http_json(inst + '/api/v1/media/' + m['id'], headers=auth)
    full = item['caption'].replace('{LINK}', item.get('link', '')) + ('\n\n' + item['tags'] if item.get('tags') else '')
    text = full if len(full) <= 490 else short_text(item, 490)[0]
    r = http_json(inst + '/api/v1/statuses', {'status': text, 'media_ids': [m['id']], 'language': 'en'}, auth)
    return 'mastodon ' + r.get('url', 'ok')

def load(n, d):
    p = os.path.join(ROOT, n)
    return json.load(open(p)) if os.path.exists(p) else d

def test_only(net):
    # post the first queued post to one network only, without moving the queue (to check a new account)
    item = load('queue.json', [])[0]; local = os.path.join(os.path.dirname(ROOT), item['image'])
    fn = {'bluesky': post_bluesky, 'mastodon': post_mastodon}.get(net)
    if not fn: raise SystemExit('Unknown network: ' + net)
    r = fn(item, local); print(r or ('%s is not set up: its secrets are missing.' % net))
    if not r: raise SystemExit(1)

def main():
    if os.environ.get('ONLY', '').strip(): return test_only(os.environ['ONLY'].strip().lower())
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
    if DRY:
        print('DRY RUN'); print(fb_text); print('---- short version:'); print(short_text(item, 290)[0]); return
    done = []; page = ig = None
    if TOKEN:
        me = api('me', {'fields': 'id,name,instagram_business_account'})
        page, ig = me['id'], (me.get('instagram_business_account') or {}).get('id')
        r = api(page + '/photos', {'url': img, 'caption': fb_text}, post=True); done.append('facebook %s' % (r.get('post_id') or r.get('id')))
    if ig:
        c = api(ig + '/media', {'image_url': img, 'caption': ig_text}, post=True)['id']
        for _ in range(30):
            st = api(c, {'fields': 'status_code'}).get('status_code')
            if st == 'FINISHED': break
            if st == 'ERROR': raise SystemExit('Instagram could not process the image.')
            time.sleep(5)
        r2 = api(ig + '/media_publish', {'creation_id': c}, post=True); done.append('instagram %s' % r2.get('id'))
    elif TOKEN: print('No Instagram account is linked to this Page: posted to Facebook only.')
    # Bluesky and Mastodon, when their secrets are set
    local = os.path.join(os.path.dirname(ROOT), item['image'])
    for fn in (post_bluesky, post_mastodon):
        try:
            r = fn(item, local)
            if r: done.append(r)
        except Exception as e: print(fn.__name__, 'skipped:', e)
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
            if not page: raise RuntimeError('no Facebook Page token')
            ph = api(page + '/photos', {'url': simg, 'published': 'false'}, post=True)['id']
            done.append('facebook story %s' % api(page + '/photo_stories', {'photo_id': ph}, post=True).get('post_id', 'ok'))
        except Exception as e: print('Facebook story skipped:', e)
    if not done: raise SystemExit('Nothing could be posted: check the secrets.')
    if from_rel: rel.pop(0); json.dump(rel, open(os.path.join(ROOT, 'release.json'), 'w'), indent=1, ensure_ascii=False)
    else: state['done'].append(item['id'])
    state['log'] = ([{'t': time.strftime('%Y-%m-%d %H:%M'), 'id': item['id'], 'where': done}] + state.get('log', []))[:60]
    json.dump(state, open(os.path.join(ROOT, 'posted.json'), 'w'), indent=1)
    print('Posted:', ', '.join(done))

if __name__ == '__main__':
    try: main()
    except RuntimeError as e: raise SystemExit(str(e))
