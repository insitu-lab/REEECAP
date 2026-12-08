"""Release candidate smoke test over actual HTTP, real worker, no private data."""
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from playwright.sync_api import sync_playwright
import json
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts'/'release-65'
OUT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{server.server_port}/'
report=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    for width in [320,390,768,1280,1920]:
        for theme in ['light','dark']:
            for lang in ['pt','en','es']:
                page=browser.new_page(viewport={'width':width,'height':900 if width>=768 else 844},accept_downloads=True,service_workers='block')
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.add_init_script(f"localStorage.setItem('reeecap-appearance','{theme}');localStorage.setItem('reeecap-language','{lang}');")
                page.goto(URL,wait_until='networkidle')
                assert page.locator('#monthlyMode').is_visible()
                assert page.locator('#monthlyExample').is_visible()
                assert page.evaluate('Math.max(document.body.scrollWidth,document.documentElement.scrollWidth)<=innerWidth+1'),(width,theme,lang)
                page.screenshot(path=str(OUT/f'home-{width}-{theme}-{lang}.png'),full_page=True)
                page.locator('#monthlyExample').click()
                assert page.locator('#monthlyDialog').is_visible()
                assert '+42%' in page.locator('.monthly-percent').first.inner_text()
                page.locator('#monthlyDialog').screenshot(path=str(OUT/f'monthly-{width}-{theme}-{lang}.png'))
                if width==390 and theme=='light' and lang=='pt':
                    with page.expect_download() as info:page.locator('.monthly-save').click()
                    info.value.save_as(str(OUT/'monthly-example.png'))
                    assert (OUT/'monthly-example.png').read_bytes().startswith(b'\x89PNG')
                    page.locator('.monthly-confirm input').uncheck()
                    assert page.locator('.monthly-percent').first.inner_text()=='—'
                    page.locator('#monthlyDay').select_option('1')
                page.locator('#closeMonthly').click()
                assert not page.locator('#monthlyDialog').is_visible()
                assert not errors,(width,theme,lang,errors)
                report.append({'width':width,'theme':theme,'lang':lang,'status':'pass'})
                page.close()
    page=browser.new_page(viewport={'width':390,'height':844},service_workers='block')
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL,wait_until='networkidle')
    page.locator('#monthlyMode').click()
    page.locator('.platform-instagram').click()
    for _ in range(3):page.locator('#tutorialNext').click()
    assert page.locator('#monthlyImportHint').is_visible()
    page.locator('#fileInput').set_input_files(str(ROOT/'tests'/'fixture-instagram.zip'))
    page.locator('#monthlyDialog').wait_for(state='visible',timeout=20000)
    assert not page.locator('#recapopOverlay').is_visible()
    assert not page.locator('.monthly-confirm input').is_checked()
    assert not errors,errors
    report.append({'import':'Instagram synthetic fixture','status':'pass'})
    browser.close()
server.shutdown()
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
