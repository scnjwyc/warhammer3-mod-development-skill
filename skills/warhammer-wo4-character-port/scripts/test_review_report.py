"""Validate reports offline; add --browser for real MP4 and browser checks."""
from pathlib import Path
import argparse
import base64
import copy
import hashlib
import json
import shutil
import subprocess
import tempfile

from build_review_report import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', action='store_true', help='另做真实视频和无界面浏览器验证')
    parser.add_argument('--browser-executable', type=Path, help='使用者已安装的Chromium／Chrome／Edge')
    args = parser.parse_args()
    if args.browser_executable and not args.browser:
        parser.error('--browser-executable需与--browser一起使用')
    ffmpeg = shutil.which('ffmpeg') if args.browser else None
    if args.browser and not ffmpeg:
        raise RuntimeError('浏览器测试需要FFmpeg生成真实测试视频；安装后重试，或不加--browser运行标准库检查')
    with tempfile.TemporaryDirectory(prefix='wo4-review-test-') as temp:
        root = Path(temp).resolve()
        assert root.parent == Path(tempfile.gettempdir()).resolve()
        # Synthetic fixtures, never character assets or claimed game footage.
        (root/'capture.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aT3sAAAAASUVORK5CYII='))
        (root/'clip.anim').write_bytes(b'synthetic-format-validation-is-outside-report-builder')
        sha = hashlib.sha256((root/'clip.anim').read_bytes()).hexdigest()
        if args.browser:
            subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc=size=48x48:rate=12:duration=0.5',
                            '-pix_fmt','yuv420p','-c:v','libx264',str(root/'capture.mp4')],check=True,capture_output=True)
        else:
            # Only exercise the builder's signature detection; not a playable video.
            (root/'capture.mp4').write_bytes(b'\x00\x00\x00\x18ftypisom' + b'\x00' * 12)
        manifest = dict(schema_version=1,report_type='actions',report_id='test-actions-r1',character='测试角色 <script>globalThis.intruded=1</script>',
            title='测试用完整动作报告',coverage=dict(scope_note='只包含合成测试夹具，不是角色预览。',expected_ids=['I01','A01']),items=[])
        for ident, name, category in [('I01','武器互动待机','待机'),('A01','攻击','普攻')]:
            manifest['items'].append(dict(id=ident,name=name,category=category,status='active' if ident=='I01' else 'candidate',source='合成测试数据',
                vfx_expected=False,vfx_in_preview=False,runtime_files=[dict(path='clip.anim',sha256=sha)],
                media=[dict(path='capture.mp4',kind='video',origin='offline_ae',view='合成测试')]))
        def run(data, filename='actions.html', **kwargs):
            path=root/'manifest.json';path.write_text(json.dumps(data,ensure_ascii=False),'utf-8')
            return build(path,root/filename,**kwargs)
        result=run(manifest)
        assert result['review_ready'] and result['actual_ids']==['I01','A01'] and result['unique_embedded_media']==1
        def rejected(data):
            try:run(data,'invalid.html')
            except ValueError:return
            raise AssertionError('Invalid manifest was accepted')
        wrong=copy.deepcopy(manifest);wrong['items'].pop();rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['items'][1]['id']='I01';rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['coverage']['expected_ids'].append('I01');rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['items'][0]['runtime_files'][0]['sha256']='0'*64;rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['items'][0]['vfx_expected']=True;wrong['items'][0]['unavailable_reason']='原特效尚未接入';rejected(wrong)
        partial=run(wrong,'partial.html',allow_incomplete=True)
        assert not partial['review_ready'] and '未完成报告' in (root/'partial.html').read_text('utf-8')
        wrong=copy.deepcopy(manifest);wrong['items'][0]['media'][0]['origin']='source_game';wrong['items'][0]['unavailable_reason']='尚无目标资源录像';rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['items'][0]['media'][0]['path']='missing.mp4';rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['in_game_verified']=True;rejected(wrong)
        skins=dict(schema_version=1,report_type='skins',report_id='test-skins-r1',character='测试角色',title='测试皮肤目录',
            coverage=dict(scope_note='两个合成皮肤条目，不是原作截图。',expected_ids=['O01','M01']),items=[])
        for ident, category, source_kind in [('O01','官方','official'),('M01','民间','mod')]:
            skins['items'].append(dict(id=ident,name='测试皮肤',category=category,source_kind=source_kind,status='candidate',source='合成测试',
                media=[dict(path='capture.png',kind='image',origin='author_capture')]))
        assert run(skins,'skins.html')['review_ready']
        wrong=copy.deepcopy(skins);wrong['items'][0]['media'][0]['origin']='generated_art';wrong['items'][0]['unavailable_reason']='没有真实截图';rejected(wrong)
        wrong=copy.deepcopy(manifest);wrong['items'][0]['media'][0]['path']='clip.anim';rejected(wrong)
        print('PASS: full coverage, duplicate/missing IDs, stale resource hashes, missing FX/video, source-only previews, real skin screenshots, and explicit incomplete mode')

        if not args.browser:
            print('PASS: standard-library report validation and embedding; real playback not checked (use --browser)')
            return
        from playwright.sync_api import sync_playwright
        with sync_playwright() as engine:
            if args.browser_executable:
                browser=engine.chromium.launch(headless=True,executable_path=str(args.browser_executable.resolve()))
            else:
                browser=None
                failures=[]
                for channel in [None,'chrome','msedge']:
                    try:
                        options={'headless':True}
                        if channel:options['channel']=channel
                        browser=engine.chromium.launch(**options)
                        break
                    except Exception as error:
                        failures.append(str(error))
                if browser is None:
                    raise RuntimeError('未找到可用浏览器；安装Playwright Chromium或用--browser-executable指定本地浏览器后重试：'+'；'.join(failures))
            try:
                for width, theme in [(320,'light'),(390,'dark'),(900,'light')]:
                    context=browser.new_context(viewport=dict(width=width,height=820),color_scheme=theme,accept_downloads=True)
                    page=context.new_page();errors=[];requests=[]
                    page.on('pageerror',lambda err:errors.append(str(err)))
                    page.on('request',lambda req:requests.append(req.url))
                    page.goto((root/'actions.html').as_uri())
                    assert page.locator('article').count()==2
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert page.evaluate('globalThis.intruded===undefined')
                    page.locator('#search').fill('A01');assert page.locator('article:visible').count()==1
                    page.locator('#search').fill('');page.locator('#category').select_option('待机')
                    assert page.locator('article:visible').count()==1
                    page.locator('#category').select_option('all')
                    page.locator('#status').select_option('candidate');assert page.locator('article:visible').count()==1
                    assert page.locator('article:visible').get_attribute('data-id')=='A01'
                    page.locator('#status').select_option('all')
                    first=page.locator('article').nth(0)
                    first.locator('.decision').select_option('revise');first.locator('.review-note').fill('调整手势')
                    first.locator('.load-preview').click()
                    page.wait_for_function('document.querySelector("video").readyState>=2')
                    first.locator('.speed').select_option('0.5');assert page.locator('video').nth(0).evaluate('(v)=>v.playbackRate')==.5
                    page.locator('#copy').click();assert 'I01 需改: 调整手势' in page.locator('#export-output').input_value()
                    with page.expect_download() as pending:page.locator('#export').click()
                    feedback=json.loads(Path(pending.value.path()).read_text('utf-8'))
                    assert feedback['character']==manifest['character'] and feedback['decisions'][0]['decision']=='revise'
                    page.reload();assert page.locator('article').nth(0).locator('.decision').input_value()=='revise'
                    changed=copy.deepcopy(manifest);changed['title']='新版动作报告';run(changed)
                    page.reload();assert page.locator('article').nth(0).locator('.decision').input_value()=='pending'
                    run(manifest)
                    page.goto((root/'partial.html').as_uri());page.locator('#status').select_option('__incomplete__')
                    assert page.locator('article:visible').count()==1
                    page.goto((root/'skins.html').as_uri());assert page.locator('article').count()==2
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.locator('article[data-id="M01"] .skin-choice').check()
                    with page.expect_download() as pending:page.locator('#export').click()
                    assert json.loads(Path(pending.value.path()).read_text('utf-8'))['selected_ids']==['M01']
                    assert not errors,errors
                    assert not any(u.startswith(('http://','https://')) for u in requests)
                    context.close()
                print('PASS: real MP4 playback; 320/390/900px light/dark layout; category/status/incomplete filters, decisions, copy, JSON export, skin selection; hash-isolated persisted feedback; no external requests or script injection')
            finally:browser.close()


if __name__=='__main__':
    main()
