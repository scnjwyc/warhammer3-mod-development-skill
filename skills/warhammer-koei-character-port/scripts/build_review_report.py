"""Build self-contained Koei character action/skin reviews from recorded media, offline."""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ORIGINS = {
    'offline_ae': '目标资源／普通AE后台预览',
    'offline_blender': '目标资源／Blender离线预览',
    'user_game': '用户提供的游戏画面',
    'source_game': '原作画面',
    'author_capture': '作者提供的皮肤截图',
    'source_shader': '原作着色器研究预览',
    'generated_art': '绘画成品／不作为原皮肤截图',
}
TARGET_VIDEO = {'offline_ae', 'offline_blender', 'user_game'}
SKIN_CAPTURE = {'offline_ae', 'offline_blender', 'user_game', 'source_game', 'author_capture'}
ID = re.compile(r'^[A-Za-z][A-Za-z0-9_-]{0,63}$')
SHA = re.compile(r'^[a-f0-9]{64}$')


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label}必须是非空文本')
    return value


def digest(path):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            checksum.update(block)
    return checksum.hexdigest()


def local_path(value, base):
    value = text(value, '本地资源路径')
    if '://' in value or value.startswith('data:'):
        raise ValueError('媒体／运行资源须先取得本地文件，生成器不下载远程资源')
    path = Path(value)
    path = (base / path).resolve() if not path.is_absolute() else path.resolve()
    if not path.is_file():
        raise ValueError(f'文件不存在：{path}')
    return path


def media_type(path, data, kind):
    suffix = path.suffix.lower()
    if kind == 'image':
        if suffix == '.png' and data.startswith(b'\x89PNG\r\n\x1a\n'):
            return 'image/png'
        if suffix in {'.jpg', '.jpeg'} and data.startswith(b'\xff\xd8'):
            return 'image/jpeg'
        if suffix == '.webp' and data.startswith(b'RIFF') and data[8:12] == b'WEBP':
            return 'image/webp'
    if kind == 'video':
        if suffix == '.mp4' and b'ftyp' in data[:128]:
            return 'video/mp4'
        if suffix == '.webm' and data.startswith(bytes.fromhex('1a45dfa3')):
            return 'video/webm'
    raise ValueError(f'媒体类型与文件不匹配，支持PNG/JPEG/WebP及MP4/WebM：{path}')


def validate(manifest, base):
    if not isinstance(manifest, dict):
        raise ValueError('报告清单的根必须是JSON对象')
    if manifest.get('schema_version') != 1 or manifest.get('report_type') not in {'actions', 'skins'}:
        raise ValueError('需要schema_version=1及report_type=actions或skins')
    kind = manifest['report_type']
    for key in ['report_id', 'character', 'title']:
        text(manifest.get(key), key)
    if not ID.fullmatch(manifest['report_id']):
        raise ValueError('report_id须为以字母开头的稳定英文／数字／下划线／连字符ID')
    coverage = manifest.get('coverage', {})
    text(coverage.get('scope_note'), 'coverage.scope_note')
    expected = coverage.get('expected_ids')
    if not isinstance(expected, list) or not expected or any(not isinstance(i, str) or not ID.fullmatch(i) for i in expected):
        raise ValueError('coverage.expected_ids须列全预期条目ID')
    if len(expected) != len(set(expected)):
        raise ValueError('expected_ids含重复ID')
    items = manifest.get('items')
    if not isinstance(items, list) or any(not isinstance(i, dict) for i in items):
        raise ValueError('items必须是条目对象列表')
    actual = [i.get('id') for i in items]
    if any(not isinstance(i, str) or not ID.fullmatch(i) for i in actual) or len(actual) != len(set(actual)):
        raise ValueError('items含无效或重复ID')
    if set(actual) != set(expected):
        raise ValueError(f'条目覆盖不完整：缺少{sorted(set(expected)-set(actual))}，多出{sorted(set(actual)-set(expected))}')
    if manifest.get('in_game_verified', False) and not manifest.get('game_evidence'):
        raise ValueError('声明游戏内通过时必须提供game_evidence')
    assets, issues, prepared = {}, [], []
    for item in items:
        for key in ['name', 'category', 'status', 'source']:
            text(item.get(key), f'{item["id"]}.{key}')
        if kind == 'skins' and item.get('source_kind') not in {'official', 'mod'}:
            raise ValueError(f'{item["id"]}须明确source_kind=official或mod')
        url = item.get('source_url')
        if url:
            parsed = urlsplit(url)
            if parsed.scheme not in {'http', 'https'} or not parsed.netloc or parsed.username or parsed.password:
                raise ValueError(f'{item["id"]}来源链接须为公开HTTP(S)页面')
        rows, runtime, item_issues = [], [], []
        files = item.get('runtime_files', [])
        if not isinstance(files, list):
            raise ValueError(f'{item["id"]}.runtime_files须为列表')
        for record in files:
            if not isinstance(record, dict):
                raise ValueError('运行资源须记录path及录制时的sha256')
            path = local_path(record.get('path'), base)
            expected_hash = record.get('sha256')
            if not isinstance(expected_hash, str) or not SHA.fullmatch(expected_hash):
                raise ValueError(f'缺少录制时资源哈希：{path}')
            current_hash = digest(path)
            if current_hash != expected_hash:
                raise ValueError(f'运行资源已变化，需重录并更新清单：{path}')
            runtime.append(dict(path=str(path), label=record.get('label', path.name), sha256=current_hash))
        media = item.get('media', [])
        if not isinstance(media, list):
            raise ValueError(f'{item["id"]}.media须为列表')
        for record in media:
            if not isinstance(record, dict) or record.get('kind') not in {'image', 'video'}:
                raise ValueError('媒体须标明kind=image或video')
            origin = record.get('origin')
            if origin not in ORIGINS:
                raise ValueError(f'未知媒体来源：{origin}')
            path = local_path(record.get('path'), base)
            blob = path.read_bytes()
            mime = media_type(path, blob, record['kind'])
            identity = hashlib.sha256(blob).hexdigest()
            if record.get('sha256') and record['sha256'] != identity:
                raise ValueError(f'预览媒体已变化：{path}')
            assets.setdefault(identity, f'data:{mime};base64,' + base64.b64encode(blob).decode('ascii'))
            rows.append(dict(asset=identity, kind=record['kind'], origin=origin,
                caption=str(record.get('caption', '')), view=str(record.get('view', '')), sha256=identity, bytes=len(blob)))
        if kind == 'actions':
            if not any(r['kind'] == 'video' and r['origin'] in TARGET_VIDEO for r in rows):
                item_issues.append('缺少基于目标资源的完整动作视频')
            if not any(Path(r['path']).suffix.lower() == '.anim' for r in runtime):
                item_issues.append('缺少录制时目标.anim及哈希')
            if not isinstance(item.get('vfx_expected'), bool) or not isinstance(item.get('vfx_in_preview'), bool):
                raise ValueError(f'{item["id"]}须明确vfx_expected及vfx_in_preview布尔值')
            if item['vfx_expected'] and not item['vfx_in_preview']:
                item_issues.append('应有特效尚未出现在预览中')
        elif not any(r['kind'] == 'image' and r['origin'] in SKIN_CAPTURE for r in rows):
            item_issues.append('缺少这套皮肤的真实截图／模型预览')
        if item_issues and not item.get('unavailable_reason'):
            raise ValueError(f'{item["id"]}缺预览时须说明unavailable_reason：{"；".join(item_issues)}')
        issues.extend(f'{item["id"]}：{reason}' for reason in item_issues)
        decision = item.get('decision', 'pending')
        if decision not in {'pending', 'keep', 'remove', 'revise'}:
            raise ValueError(f'无效审核状态：{decision}')
        details = item.get('details', {})
        if not isinstance(details, dict):
            raise ValueError('details须为字段名到实测值的对象')
        prepared.append(dict(item, media=rows, runtime_files=runtime, problems=item_issues, decision=decision))
    return prepared, assets, issues


CSS = r'''
:root{color-scheme:light dark;font-family:system-ui,sans-serif;line-height:1.55;background:Canvas;color:CanvasText}
*{box-sizing:border-box}body{margin:0}main{max-width:1120px;margin:auto;padding:16px;min-width:0;overflow-wrap:anywhere}
h1{font-size:1.65rem;margin:.3em 0}h2{font-size:1.2rem;margin:0}p{margin:.6em 0}
header,.toolbar,article{border:1px solid GrayText;border-radius:10px;padding:14px;margin-bottom:14px;min-width:0}
input,select,button,textarea{font:inherit;color:CanvasText;background:Canvas;border:1px solid GrayText;border-radius:6px;padding:.55em;max-width:100%}
button{cursor:pointer;min-height:42px}label{display:block}textarea{display:block;width:100%;min-height:68px;resize:vertical}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:end}.toolbar label{flex:1;min-width:130px}
.cards{display:grid;gap:14px;grid-template-columns:minmax(0,1fr)}article{margin:0;overflow-wrap:anywhere}
.meta{font-size:.9rem;color:GrayText}.badge{display:inline-block;border:1px solid GrayText;border-radius:5px;padding:1px 6px;margin:3px 4px 3px 0}
.warning{border:2px dashed GrayText;padding:10px;font-weight:600}.note{white-space:pre-wrap}.media{margin:12px 0}
img,video{display:block;max-width:100%;width:100%;height:auto;max-height:560px;object-fit:contain;border:1px solid GrayText}
.media-controls{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.media-controls select{flex:1;min-width:80px}
dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:5px 10px}dt{font-weight:600}dd{margin:0;white-space:pre-wrap}
summary{cursor:pointer;margin:8px 0}fieldset{border:0;padding:0;margin-top:12px}a{color:LinkText}#export-output{width:100%;min-height:160px}
[hidden]{display:none!important}@media(min-width:760px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}}
'''


JS = r'''
const data=JSON.parse(document.getElementById('report-data').textContent), key='wo4-review:'+data.report_id+':'+data.manifest_sha256;
let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}
const cards=[...document.querySelectorAll('article[data-id]')];
function state(){return cards.map(c=>({id:c.dataset.id,name:c.querySelector('h2').textContent,
 decision:c.querySelector('.skin-choice')?(c.querySelector('.skin-choice').checked?'keep':'pending'):c.querySelector('.decision').value,
 note:c.querySelector('.review-note').value}))}
function persist(){try{localStorage.setItem(key,JSON.stringify(Object.fromEntries(state().map(x=>[x.id,x]))))}catch(e){}}
for(const c of cards){const row=saved[c.dataset.id];if(row){const s=c.querySelector('.skin-choice');if(s)s.checked=row.decision==='keep';else c.querySelector('.decision').value=row.decision;c.querySelector('.review-note').value=row.note||''}
 c.addEventListener('change',persist);c.querySelector('.review-note').addEventListener('input',persist)}
for(const img of document.querySelectorAll('img[data-asset]'))img.src=data.assets[img.dataset.asset];
for(const box of document.querySelectorAll('.video-box')){const v=box.querySelector('video');
 box.querySelector('.load-preview').addEventListener('click',()=>{if(!v.getAttribute('src'))v.src=data.assets[v.dataset.asset];v.play().catch(()=>{})});
 box.querySelector('.speed').addEventListener('change',e=>v.playbackRate=Number(e.target.value));
 box.querySelector('.loop').addEventListener('change',e=>v.loop=e.target.checked);
 v.addEventListener('play',()=>document.querySelectorAll('video').forEach(other=>{if(other!==v)other.pause()}))}
function filter(){const q=document.getElementById('search').value.toLowerCase(),cat=document.getElementById('category').value,status=document.getElementById('status').value;let count=0;
 for(const c of cards){const matchStatus=status==='all'||(status==='__incomplete__'?c.dataset.incomplete==='true':status===c.dataset.status);
 c.hidden=!((cat==='all'||cat===c.dataset.category)&&matchStatus&&c.dataset.search.includes(q));if(!c.hidden)count++;else c.querySelectorAll('video').forEach(v=>v.pause())}
 document.getElementById('visible-count').textContent='当前显示 '+count+' / '+cards.length+' 条'}
document.getElementById('search').addEventListener('input',filter);document.getElementById('category').addEventListener('change',filter);document.getElementById('status').addEventListener('change',filter);filter();
function result(){const decisions=state();return{report_id:data.report_id,character:data.character,report_type:data.report_type,
 manifest_sha256:data.manifest_sha256,review_ready:data.review_ready,selected_ids:decisions.filter(d=>d.decision==='keep').map(d=>d.id),decisions}}
document.getElementById('export').addEventListener('click',()=>{const content=JSON.stringify(result(),null,2),blob=new Blob([content],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download=data.report_id+'_审核意见.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
document.getElementById('copy').addEventListener('click',async()=>{const r=result(),body=r.decisions.filter(d=>d.decision!=='pending'||d.note).map(d=>d.id+' '+({keep:'保留',remove:'取消',revise:'需改',pending:'待定'}[d.decision])+': '+d.note).join('\n'),content=r.character+' / '+r.report_id+'\n'+body;
 const out=document.getElementById('export-output');out.hidden=false;out.value=content;out.focus();out.select();try{await navigator.clipboard.writeText(content)}catch(e){}});
'''


def value_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def render(manifest, prepared, assets, issues, manifest_hash):
    esc = lambda value: html.escape(str(value), quote=True)
    categories = list(dict.fromkeys(i['category'] for i in prepared))
    statuses = list(dict.fromkeys(i['status'] for i in prepared))
    status_labels = {'candidate':'候选','active':'活动','library':'仅动作库','selected':'已选','rejected':'取消','cancelled':'取消','blocked':'待补齐'}
    cards = []
    for item in prepared:
        media = []
        for row in item['media']:
            caption = esc(' / '.join(s for s in [row['view'], ORIGINS[row['origin']], row['caption']] if s))
            if row['kind'] == 'image':
                content = f'<img loading="lazy" data-asset="{row["asset"]}" alt="{esc(item["name"])} {caption}">'
            else:
                content = f'''<div class="video-box"><video controls playsinline preload="none" data-asset="{row['asset']}"></video>
<div class="media-controls"><button class="load-preview" type="button">载入／播放</button><select class="speed" aria-label="播放速度"><option value="0.5">0.5倍</option><option value="1" selected>1倍</option><option value="1.5">1.5倍</option></select><label><input class="loop" type="checkbox">循环</label></div></div>'''
            media.append(f'<figure class="media">{content}<figcaption class="meta">{caption}</figcaption></figure>')
        detail = ''.join(f'<dt>{esc(k)}</dt><dd>{esc(value_text(v))}</dd>' for k, v in item.get('details', {}).items())
        runtime = ''.join(f'<p class="meta">{esc(r["label"])}<br>SHA-256 {r["sha256"]}</p>' for r in item['runtime_files'])
        source_link = f'<a href="{esc(item["source_url"])}" target="_blank" rel="noopener noreferrer">查看来源页面</a>' if item.get('source_url') else ''
        problem = f'<p class="warning">未完成：{esc("；".join(item["problems"]))}<br>{esc(item.get("unavailable_reason", ""))}</p>' if item['problems'] else ''
        if manifest['report_type'] == 'skins':
            review = '<label><input class="skin-choice" type="checkbox"'+(' checked' if item['decision'] == 'keep' else '')+'>选择这套皮肤</label>'
        else:
            review = '<label>动作取舍 <select class="decision">'+''.join(f'<option value="{k}"'+(' selected' if item['decision'] == k else '')+f'>{label}</option>' for k,label in [('pending','待定'),('keep','保留'),('remove','取消'),('revise','需改')])+'</select></label>'
        cards.append(f'''<article data-id="{esc(item['id'])}" data-category="{esc(item['category'])}" data-status="{esc(item['status'])}" data-incomplete="{str(bool(item['problems'])).lower()}" data-search="{esc((item['id']+' '+item['name']+' '+item['source']+' '+item['status']+' '+item['category']).lower())}">
<h2>{esc(item['id'])} · {esc(item['name'])}</h2><p><span class="badge">{esc(item['category'])}</span><span class="badge">{esc(status_labels.get(item['status'],item['status']))}</span></p>
<p class="meta">来源：{esc(item['source'])} {source_link}</p>{problem}<p class="note">{esc(item.get('notes',''))}</p>{''.join(media)}
<details><summary>参数与运行资源</summary><dl>{detail}</dl>{runtime}</details><fieldset>{review}<label>审核意见<textarea class="review-note" placeholder="记录要保留、取消或修改的部分"></textarea></label></fieldset></article>''')
    status = '预览齐全，可逐项审核' if not issues else f'未完成报告：{len(issues)}项问题；不能视为已完成审核'
    data = dict(report_id=manifest['report_id'], character=manifest['character'], report_type=manifest['report_type'],
                manifest_sha256=manifest_hash, review_ready=not issues, assets=assets)
    payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    game_status = ('用户游戏验证证据：'+str(manifest['game_evidence'])) if manifest.get('in_game_verified') else '这是视觉审核报告，游戏内表现尚未确认；预览来源见每段标签。'
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(manifest['title'])}</title><style>{CSS}</style></head><body><main>
<header><h1>{esc(manifest['title'])}</h1><p>{esc(manifest['character'])} · {esc(manifest['report_id'])}</p><p>{esc(manifest['coverage']['scope_note'])}</p>
<p class="{'warning' if issues else ''}">{esc(status)}。清单覆盖 {len(prepared)} / {len(manifest['coverage']['expected_ids'])} 条。</p><p>{esc(game_status)}</p><p class="meta">选择仅保存在本页；复制或导出意见后发送给制作者，不会自动导入资源或修改Pack。</p></header>
<section class="toolbar"><label>ID／名称搜索<input id="search" type="search"></label><label>分类<select id="category"><option value="all">全部分类</option>{''.join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in categories)}</select></label><label>条目状态<select id="status"><option value="all">全部状态</option><option value="__incomplete__">预览未完成</option>{''.join(f'<option value="{esc(s)}">{esc(status_labels.get(s,s))}</option>' for s in statuses)}</select></label><button id="copy">复制审核意见</button><button id="export">下载审核JSON</button><span id="visible-count"></span></section>
<textarea id="export-output" hidden aria-label="可复制的审核意见"></textarea><section class="cards">{''.join(cards)}</section>
<p class="meta">清单SHA-256：{manifest_hash}</p></main><script id="report-data" type="application/json">{payload}</script><script>{JS}</script></body></html>'''


def build(manifest_path, output, allow_incomplete=False):
    manifest_path, output = Path(manifest_path).resolve(), Path(output).resolve()
    if output.suffix.lower() != '.html' or output == manifest_path:
        raise ValueError('输出须为独立的.html文件')
    manifest = json.loads(manifest_path.read_text('utf-8-sig'))
    prepared, assets, issues = validate(manifest, manifest_path.parent)
    if issues and not allow_incomplete:
        raise ValueError('报告预览尚未齐全：'+'；'.join(issues)+'。仅中间交付可显式使用--allow-incomplete')
    manifest_hash = digest(manifest_path)
    page = render(manifest, prepared, assets, issues, manifest_hash)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, 'utf-8', newline='\n')
    receipt = dict(schema_version=1, report_id=manifest['report_id'], report_type=manifest['report_type'], character=manifest['character'],
        report=str(output), html_sha256=digest(output), html_bytes=output.stat().st_size, manifest_sha256=manifest_hash,
        expected_ids=manifest['coverage']['expected_ids'], actual_ids=[i['id'] for i in prepared], review_ready=not issues,
        issues=issues, unique_embedded_media=len(assets),
        runtime_files={i['id']:i['runtime_files'] for i in prepared}, media={i['id']:i['media'] for i in prepared})
    output.with_suffix('.html.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', 'utf-8')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--allow-incomplete', action='store_true', help='仅用于显式标为未完成的中间报告')
    args = parser.parse_args()
    try:
        result = build(args.manifest, args.output, args.allow_incomplete)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f'报告未生成：{error}。请修正清单／媒体后重试。', file=sys.stderr)
        return 2
    print(json.dumps({k:result[k] for k in ['report','report_type','actual_ids','review_ready','html_bytes']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
