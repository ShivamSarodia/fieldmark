"""Exercise real touch swipes, dates and photo evidence on mobile."""
from shutil import which
import sys
from playwright.sync_api import sync_playwright

def exercise(browser, url, width):
    page = browser.new_page(viewport=dict(width=width, height=780), is_mobile=True, has_touch=True)
    page.set_default_timeout(12000)
    page.clock.set_fixed_time('2026-06-15T12:00:00')
    client = page.context.new_cdp_session(page)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    loc = page.locator
    maps = []
    page.on('request', lambda req: maps.append(req.url) if '/ranges/' in req.url else None)

    def swipe(left):
        for k in range(12):
            x = width*(.82-.64*k/11)
            client.send('Input.dispatchTouchEvent', dict(type='touchMove' if k else 'touchStart',
                        touchPoints=[dict(x=x if left else width-x, y=215)]))
        client.send('Input.dispatchTouchEvent', dict(type='touchEnd', touchPoints=[]))
        page.wait_for_timeout(540)

    def check_map_gestures():
        assert not loc('.rangeInfo a').count()
        frame = loc('.rangeFrame')
        box = frame.bounding_box()
        x, y = box['x'] + box['width']/2, box['y'] + box['height']/2
        image = loc('.rangeMap')

        def touch(event, *points):
            client.send('Input.dispatchTouchEvent', dict(type='touch'+event,
                        touchPoints=[dict(id=i, x=x+dx, y=y+dy) for i, (dx,dy) in enumerate(points)]))

        def view():
            return image.evaluate('svg=>svg.getAttribute("viewBox").split(" ").map(Number)')

        original = view()
        for dx, dy, levels in [(1, 0, [3]), (0, 1, [3, 9, 27, 30])]:
            for scale in levels:
                for n in range(25, 76, 10):
                    touch('Start' if n == 25 else 'Move', (-dx*n, -dy*n), (dx*n, dy*n))
                touch('End')
                page.wait_for_timeout(100)
                left, top, w, h = view()
                assert abs(original[2]/w-scale) < .1, view()
                assert abs(left+w/2-original[2]/2) < 2
                assert abs(top+h/2-original[3]/2) < 2
            # Only the visible coordinates change, even at 30×.
            assert image.bounding_box() == box
            assert page.evaluate('visualViewport.scale') == 1
            touch('Start', (-50, -20))
            touch('Move', (50, 20))
            touch('End')
            page.wait_for_timeout(100)
            moved = view()
            assert abs((left-moved[0])*box['width']/w-100) < 2
            assert abs((top-moved[1])*box['height']/h-40) < 2
            assert loc('[data-act=distribution]').get_attribute('aria-pressed') == 'true'
            for _ in range(2):
                page.touchscreen.tap(x, y)
            page.wait_for_timeout(100)
            assert view() == original
        frame.press('+')
        assert view()[2] < original[2]
        frame.press('ArrowRight')
        for _ in range(9):
            frame.press('+')
        assert original[2]/view()[2] == 30
        frame.press('-')
        assert original[2]/view()[2] == 20
        frame.press('0')
        assert view() == original
        assert abs(box['width']-width) < 1
        frame.press('+')
        zoomed = view()
        loc('.rangeExpand').tap()
        loc('.rangeZoom[open] .rangeFrame').wait_for()
        assert view() == zoomed
        frame.press('Escape')
        loc('.rangeView > .rangeFrame').wait_for()
        assert view() == zoomed
        frame.press('0')
        assert len(maps) == 1 and maps[0].endswith('/ranges/westan.svg'), maps

    def at(i):
        loc("#zoom[open]").wait_for()
        assert loc('.num').inner_text() == f'{i+1} / 11'
        assert loc('#slides').evaluate('(s,i)=>Math.abs(s.scrollLeft-s.clientWidth*i)<2', i)
        assert not loc('#slides .sizeBadge').count()
        assert loc('#slides img').count() <= 3
        loc(f'.slide[data-index="{i}"] img').wait_for()

    page.goto(url+'#bird/9919', wait_until='domcontentloaded')
    assert loc('.tile').first.locator('strong').inner_text() == 'Breeding male'
    assert loc('.tile .season[data-match=true]').count() == 1
    assert loc('.tile .season[data-match=false]').count() == 1
    assert loc('.tile .season').count() == 2
    assert loc('.tile .season[data-match=false]').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(239, 240, 241)'
    assert loc('.tile .season[data-match=true]').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(227, 242, 230)'
    assert 'unknown' not in loc('#viewer').inner_text().lower()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    loc('[data-act=distribution]').tap()
    loc('.rangeLegend').wait_for()
    loc('.rangeMap').wait_for()
    check_map_gestures()
    assert loc('.breeding span').inner_text() == 'Jun–Jul'
    assert loc('.migration span').inner_text() == 'Apr–Jun · Jul–Nov'
    assert loc('.nonbreeding span').inner_text() == 'Nov–Apr'
    # November–April wraps across New Year. Migration has two distinct windows.
    def spans(season):
        return loc(f'.{season} .seasonTrack i').evaluate_all(
            'bars=>bars.map(b=>[+b.style.gridColumnStart,+b.style.gridColumnEnd-1])')
    assert spans('resident') == [[1, 12]]
    assert spans('breeding') == [[6, 7]]
    assert spans('migration') == [[4, 6], [7, 11]]
    assert spans('nonbreeding') == [[11, 12], [1, 4]]
    assert 'Jan' not in loc('.rangeLegend').inner_text()
    loc('.rangeLegend .migration').tap()
    assert loc('.rangeLegend .migration').get_attribute('aria-pressed') == 'true'
    assert loc('.rangeMap use[href="#breeding0"]').first.evaluate('el=>+el.style.opacity') < 1
    loc('.rangeLegend .migration').tap()
    assert loc('.rangeMap use[href="#breeding0"]').first.evaluate('el=>+el.style.opacity') == 1
    assert not loc('.yearChart').count()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    loc('[data-act=distribution]').press('ArrowLeft')
    assert loc('[data-act=photos]').get_attribute('aria-pressed') == 'true'
    loc('[data-act=art]').tap()
    loc('.tile').first.tap()
    at(0)
    assert loc('.months [aria-current=true]').inner_text() == 'Jun'
    assert loc('.months [data-state=yes]').count() == 6
    swipe(True)
    at(1)
    assert loc('#caption strong').inner_text() == 'Nonbreeding male'
    assert loc('.months [aria-current=true]').get_attribute('data-state') == 'no'
    swipe(False)
    at(0)
    page.keyboard.press('ArrowRight')
    at(1)
    page.keyboard.press('Escape')
    loc('#zoom').wait_for(state='hidden')
    swipe(True)
    assert loc('[data-act=flight]').get_attribute('aria-pressed')=='true'
    assert 'Flight' not in loc('#viewer').inner_text()
    assert 'Breeding male' in loc('.tile strong').all_text_contents()
    loc('.tile').filter(has_text='Breeding male').first.tap()
    loc("#zoom[open]").wait_for()
    assert loc('#caption strong').inner_text() == 'Breeding male'
    loc('[data-act=collapse]').tap()
    swipe(True)
    assert loc('[data-act=photos]').get_attribute('aria-pressed')=='true'
    assert loc('.tile').count()==4
    assert loc('.tile strong').all_text_contents().count('Breeding male')>=1
    assert loc('.observed[data-match=true]').count()==0
    assert loc(".tile:has(.season:not(.observed)) .observed").count()==0
    assert loc('.tile').last.inner_text().strip() == ''
    assert loc('.detailBar .sizeBadge').inner_text().endswith('″')
    assert not loc('#viewer .sizeBadge').count()
    assert 'Photo ' not in loc('#viewer').inner_text()
    gray = 'rgb(239, 240, 241)'
    other = loc('.observed[data-match=false]')
    assert other.evaluate('el=>getComputedStyle(el).backgroundColor') == gray
    other.tap()
    loc("#zoom[open]").wait_for()
    assert loc('#caption .observed').evaluate('el=>getComputedStyle(el).backgroundColor') == gray
    assert loc('#caption [data-state=observed]').inner_text() == 'Sep'
    assert loc('#caption strong, #caption p').count() == 0
    loc('[data-act=collapse]').tap()
    loc('.tile').last.tap()
    loc("#zoom[open]").wait_for()
    assert loc('#caption').inner_text() == ''
    loc('[data-act=collapse]').tap()
    loc('.tile').first.tap()
    at(7)
    swipe(True)
    at(8)
    swipe(False)
    at(7)
    loc('[data-act=collapse]').tap()
    swipe(False)
    assert loc('[data-act=flight]').get_attribute('aria-pressed')=='true'
    # Distinguish older grouped eBird taxa, two-species profiles and gaps.
    for taxon, codes in [(236942, ['greegr']), (117008, ['arcwar1', 'arcwar2'])]:
        page.goto(url+f'#bird/{taxon}', wait_until='domcontentloaded')
        loc('[data-act=distribution]').tap()
        loc('.rangeLegend').first.wait_for()
        for frame in loc('.rangeFrame').all():
            frame.locator('.rangeMap').wait_for()
        assert loc('.rangeFrame').evaluate_all("frames=>frames.map(f=>f.dataset.src)") == [
            f'ranges/{code}.svg' for code in codes]
        if taxon == 236942:
            assert 'Great Egret' in loc('.rangeScope').inner_text()
        else:
            assert loc('.rangeInfo h3').all_text_contents() == ['Arctic Warbler', 'Kamchatka Leaf Warbler']
    missing = page.evaluate("birds.find(b=>b.name==='Smew').id")
    page.goto(url+f'#bird/{missing}', wait_until='domcontentloaded')
    loc('[data-act=distribution]').tap()
    page.get_by_text('No seasonal range map available', exact=False).wait_for()
    assert not loc('.rangeMap').count()
    assert not errors, errors
    page.close()
    print('PASS', width, 'gallery tabs, touch swipe in both directions, keyboard, month highlighting and photos')

if __name__ == '__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=which('chromium'))
        for width in [390,320]:
            exercise(b,sys.argv[1] if len(sys.argv)>1 else 'http://localhost:8088/',width)
        b.close()
