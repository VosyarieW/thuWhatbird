"""Optional Playwright smoke test using local FastAPI responses only."""
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
import os
from tempfile import TemporaryDirectory
tmp=TemporaryDirectory()
os.environ['BIRDID_DB']=tmp.name+'/test.sqlite3'
os.environ['DEEPSEEK_API_KEY']=''
from birdid.api.main import app
from urllib.parse import urlsplit

client=TestClient(app)
from pathlib import Path
species=client.get("/species").content
sid=client.post('/session/new').json()['session_id']
result=client.post('/chat',json={'session_id':sid,'message':'我看到一只黑白相间的鸟，在树上叫'}).json()
assert len(result['candidates'])>=3
def serve(route):
    path=urlsplit(route.request.url).path
    if path=="/species": return route.fulfill(body=species,content_type="application/json")
    return route.fulfill(path=Path("web")/(path.strip("/") or "index.html"))


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    for width in [1280,390]:
        page=browser.new_page(viewport={'width':width,'height':844})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/*',serve)
        page.set_default_timeout(7000)
        page.goto('http://localhost/')
        page.evaluate('data=>renderResponse(data)',result)
        page.wait_for_function("Array.from(document.querySelectorAll('.candidate img')).every(x=>x.naturalWidth && x.src.endsWith('.jpg'))")
        assert page.locator('#input').is_visible()
        page.locator('.result-photo').first.click()
        page.wait_for_selector('#zoom[open]')
        page.keyboard.press('Escape')
        page.click('#compare-results')
        page.wait_for_selector('#atlas .result-row')
        assert page.locator('#atlas img').count()==3
        page.locator('#atlas img').first.click()
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        page.locator('.candidate .name').first.click()
        page.wait_for_selector('.species-card.highlight')
        page.select_option('#guide-photos','sex')
        page.fill('#guide-search','绿头鸭')
        page.click('.thumb')
        page.click('#atlas .photo',timeout=1200)
        page.wait_for_function("document.querySelector('#zoom img').naturalWidth>0")
        page.keyboard.press('Escape')
        for tab in ['雌雄对比','幼鸟与成鸟','相似鸟种']:
            page.get_by_text(tab,exact=True).click()
            page.wait_for_function("Array.from(document.querySelectorAll('#atlas img')).filter(x=>x.naturalWidth).length===2")
        page.select_option('#atlas select',index=3)
        assert page.locator('#atlas').evaluate('x=>x.scrollWidth<=x.clientWidth+1')
        page.keyboard.press('Escape')
        assert not errors,errors
        print(width,'OK')
        page.close()
    browser.close()


