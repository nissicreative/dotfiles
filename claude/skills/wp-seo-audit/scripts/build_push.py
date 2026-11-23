#!/usr/bin/env python3
"""Turn edits.json into self-verifying PHP batches for bricks/execute-php, after a local dry run.

Usage: build_push.py <export.json> <edits.json> <out_dir> [--max-chars 55000]

edits.json (all keys optional; IDs as strings):
{
  "content": {"314": [["old text as rendered", "new text"], ["401(K)", "401(k)", "all"]]},
  "raw":     {"338": [["exact raw HTML substring", "replacement HTML"]]},
  "title":   {"267": "What Is a QDRO?"},
  "seo_title": {"314": "How Is Alimony Calculated?"},
  "desc":    {"314": "Alimony is based on ..."},
  "kw":      {"314": "how is alimony calculated"},
  "alt":     {"1362": "Calculator and fountain pen on financial paperwork"}   # attachment IDs
}
"content" pairs are written the way the text reads on the page. The matcher tolerates the differences between
rendered and raw text (straight/curly quotes, &nbsp;, ..., entities, collapsed whitespace) and must find exactly one
match unless the third element is "all". Raw edits are exact. Empty "new" deletes a sentence; leading space left at
the start of a paragraph is tidied.

The dry run prints every miss/multi-match and length problem and exits non-zero before writing anything if there are
misses. Each PHP batch re-checks every operation against the live content, compares md5 with the local result before
saving, saves with wp_update_post (revisioned), and re-checks md5 after saving. Output per post: "ID:ok" or an error.
Also writes undo.json with the previous meta/alt values (post content is covered by WP revisions).
"""
import base64, hashlib, json, pathlib, re, sys, zlib

exp = json.load(open(sys.argv[1]))
E = json.load(open(sys.argv[2]))
out = pathlib.Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
MAXC = int(sys.argv[sys.argv.index('--max-chars') + 1]) if '--max-chars' in sys.argv else 55000
posts = {str(p['id']): p for p in exp['posts']}
plugin = exp['plugin']
WS = r'(?:\s|&nbsp;|&#160;|\xa0)+'


def pat(s):
    o = []
    for ch in s:
        if ch.isspace():
            if not o or o[-1] != WS: o.append(WS)
        elif ch in "'’‘": o.append(r"(?:'|’|‘|&#8217;|&#8216;|&rsquo;|&lsquo;|&#039;)")
        elif ch in '"“”': o.append(r'(?:"|“|”|&quot;|&#8220;|&#8221;|&ldquo;|&rdquo;)')
        elif ch == '…': o.append(r'(?:…|\.\.\.|&#8230;|&hellip;)')
        elif ch in '–—': o.append(r'(?:–|—|-|&#8211;|&#8212;|&ndash;|&mdash;)')
        elif ch == '&': o.append(r'(?:&amp;|&)')
        else: o.append(re.escape(ch))
    return ''.join(o)


TIDY1 = re.compile(r'(<p[^>]*>)(?:[ \t\r\n\f\v]|&nbsp;|\xa0)+')
TIDY2 = re.compile(r'^(?:[ \t\r\n\f\v]|\xa0)+')
problems, items, undo = [], [], {'meta': {}, 'alt': {}}
ids = sorted(set(E.get('content', {})) | set(E.get('raw', {})) | set(E.get('title', {})) | set(E.get('seo_title', {}))
             | set(E.get('desc', {})) | set(E.get('kw', {})), key=int)
for i in ids:
    p = posts.get(i)
    if not p:
        problems.append(f'{i}: not in export'); continue
    d = {'id': int(i)}
    if (E.get('content', {}).get(i) or E.get('raw', {}).get(i)):
        if p['bricks_built'] or p['raw'] is None:
            problems.append(f'{i}: Bricks-built post; edit its elements with Bricks abilities instead'); continue
        c, ops = p['raw'], []
        for old, new in E.get('raw', {}).get(i, []):
            if c.count(old) != 1:
                problems.append(f'{i}: raw edit matched {c.count(old)}x: {old[:60]!r}'); continue
            ops.append([old, new, 0]); c = c.replace(old, new, 1)
        for e in E.get('content', {}).get(i, []):
            old, new, allf = e[0], e[1], len(e) > 2 and e[2] == 'all'
            hits = [m.group(0) for m in re.finditer(pat(old), c)]
            if not hits:
                problems.append(f'{i}: no match: {old[:70]!r}'); continue
            if len(hits) > 1 and not allf:
                problems.append(f'{i}: {len(hits)} matches (add "all" or more context): {old[:60]!r}'); continue
            for h in (sorted(set(hits), key=len, reverse=True) if allf else hits[:1]):
                if not allf and c.count(h) != 1:
                    problems.append(f'{i}: raw form not unique: {h[:60]!r}'); break
                ops.append([h, new, 1 if allf else 0]); c = c.replace(h, new) if allf else c.replace(h, new, 1)
        c = TIDY2.sub('', TIDY1.sub(r'\1', c))
        if c != p['raw']:
            d['ops'] = ops; d['md5'] = hashlib.md5(c.encode()).hexdigest()
            (out / 'preview').mkdir(exist_ok=True); (out / 'preview' / f'{i}.html').write_text(c)
    for k in ('title', 'seo_title', 'desc', 'kw'):
        if i in E.get(k, {}):
            d[k] = E[k][i]
    undo['meta'][i] = {'title': p['title'], **{k: p['seo'].get(k) for k in ('title', 'desc', 'kw')}}
    if len(d) > 1:
        items.append(d)

for i, t in E.get('seo_title', {}).items():
    if len(t) > 60: problems.append(f'{i}: SEO title {len(t)} chars (>60): {t}')
for i, t in E.get('desc', {}).items():
    if not 120 <= len(t) <= 158: problems.append(f'{i}: description {len(t)} chars: {t[:50]}...')
thumbs = {str(p['thumb']['id']): p['thumb'].get('alt') for p in exp['posts'] if p.get('thumb')}
for a in E.get('alt', {}):
    undo['alt'][a] = thumbs.get(a, '(not a featured image in export; read before overwriting)')

print('\n'.join(problems) if problems else 'dry run clean')
if any('no match' in x or 'matches' in x or 'not unique' in x or 'matched' in x or 'Bricks-built' in x or 'not in export' in x for x in problems):
    sys.exit('Fix the edits above and rerun; nothing written.')

PHP = r'''$P=json_decode(gzuncompress(base64_decode('BLOB')),true);$plugin=$P['plugin'];$out=[];
$K=['yoast'=>['_yoast_wpseo_title','_yoast_wpseo_metadesc','_yoast_wpseo_focuskw'],'rankmath'=>['rank_math_title','rank_math_description','rank_math_focus_keyword'],'tsf'=>['_genesis_title','_genesis_description',null]];
$setmeta=function($id,$t,$d,$kw) use($plugin,$K){
  if(isset($K[$plugin])){ [$a,$b,$c]=$K[$plugin]; if($t!==null) update_post_meta($id,$a,$t); if($d!==null) update_post_meta($id,$b,$d); if($kw!==null && $c) update_post_meta($id,$c,$kw); return; }
  $ps=(array)get_post_meta($id,'_bricks_page_settings',true); if($t!==null) $ps['documentTitle']=$t; if($d!==null) $ps['metaDescription']=$d; update_post_meta($id,'_bricks_page_settings',$ps);
};
foreach($P['items'] as $d){$id=$d['id'];$r=[$id];
 $setmeta($id,$d['seo_title']??null,$d['desc']??null,$d['kw']??null);
 $u=['ID'=>$id];
 if(isset($d['ops'])){ $c=get_post_field('post_content',$id,'raw'); $ok=true;
   foreach($d['ops'] as $op){ $n=substr_count($c,$op[0]); if($n<1||(!$op[2]&&$n!==1)){ $ok=false; $r[]='OPFAIL('.substr($op[0],0,30).')'; break; } $c=$op[2]?str_replace($op[0],$op[1],$c):implode($op[1],explode($op[0],$c,2)); }
   $c=preg_replace('/(<p[^>]*>)(?:[ \t\r\n\f\v]|&nbsp;|\x{00a0})+/u','$1',$c); $c=preg_replace('/^(?:[ \t\r\n\f\v]|\x{00a0})+/u','',$c);
   if($ok&&md5($c)===$d['md5']) $u['post_content']=$c; elseif($ok) $r[]='PREMD5(content changed since export?)';
 }
 if(isset($d['title'])) $u['post_title']=$d['title'];
 $res=wp_update_post(wp_slash($u),true); if(is_wp_error($res)) $r[]='ERR '.$res->get_error_message();
 if(isset($u['post_content'])){ clean_post_cache($id); $r[]=md5(get_post_field('post_content',$id,'raw'))===$d['md5']?'ok':'POSTMD5'; } else $r[]='meta';
 $out[]=implode(':',$r);}
foreach(($P['alt']??[]) as $aid=>$alt){ update_post_meta((int)$aid,'_wp_attachment_image_alt',$alt); $out[]="alt$aid"; }
if(!empty($P['purge'])){ foreach(['swcfpc_purge_cache','wpo_cache_flush','sg_cachepress_purge_cache','litespeed_purge_all','w3tc_flush_all','wp_rocket_clean_domain'] as $h){ if(has_action($h)){ do_action($h); $out[]="purged:$h"; } } if(function_exists('rocket_clean_domain')) rocket_clean_domain(); }
echo implode(' ',$out);'''

batches, cur = [], []
enc = lambda b: base64.b64encode(zlib.compress(json.dumps(b, ensure_ascii=False).encode(), 9)).decode()
for d in items:
    if cur and len(enc({'plugin': plugin, 'items': cur + [d]})) > MAXC - 3000:
        batches.append(cur); cur = []
    cur.append(d)
batches.append(cur)
for n, b in enumerate(batches, 1):
    last = n == len(batches)
    payload = {'plugin': plugin, 'items': b, 'alt': E.get('alt', {}) if last else {}, 'purge': last}
    (out / f'push-{n:02d}.php').write_text(PHP.replace('BLOB', enc(payload)))
(out / 'undo.json').write_text(json.dumps(undo, ensure_ascii=False, indent=1))
print(f'plugin={plugin} posts={len(items)} content_changes={sum("ops" in d for d in items)} alt={len(E.get("alt", {}))} '
      f'batches={len(batches)} -> {out}/push-NN.php (send each file\'s contents as the execute-php code)')
