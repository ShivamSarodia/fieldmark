"""Exercise the real worker and browser storage with a simulated phone location."""
from datetime import datetime, timezone
from shutil import which
import sys

from playwright.sync_api import sync_playwright


def exercise(browser, url):
    ctx = browser.new_context(
        viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
        timezone_id="America/Los_Angeles", permissions=["geolocation"],
        geolocation={"latitude": 37.76, "longitude": -122.43})
    page = ctx.new_page()
    workers, downloads, errors = [], [], []
    page.on("worker", lambda w: workers.append(w.url))
    ctx.on("request", lambda r: downloads.append(r.url) if ".bin?" in r.url else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.set_fixed_time(datetime(2026, 2, 7, 23, tzinfo=timezone.utc))
    loc = page.locator

    # Only the nearby previews have DOM nodes. Check the filtered checklist and
    # the totals exposed by each scrollable group independently of the viewport.
    def total():
        return loc('.samples').evaluate_all("rows=>rows.reduce((n,s)=>n+Number(s.dataset.count),0)")

    def colors(el):
        return el.evaluate("e=>[getComputedStyle(e).color,getComputedStyle(e).backgroundColor]")

    def ready():
        page.wait_for_selector('#locationButton[data-state="on"]')
        page.wait_for_selector('.sample .sizeBadge[data-rate=red]')
        assert loc('.sample .sizeBadge').evaluate_all("""els=>els.every(e=>{
            const pct=nearby.frequency(e.dataset.birdId).percent;
            return e.dataset.rate===(pct<1?'red':pct<5?'yellow':'green');
        })""")

    def settings():
        loc('#locationButton').tap()
        loc('#settingsTitle').wait_for()

    page.goto(url, wait_until="domcontentloaded")
    loc(".sample").first.wait_for()
    assert not workers and total() == 696
    assert not loc('.sample [data-rate]:not([data-rate=""])').count()
    page.evaluate("""localStorage.setItem('fieldmark.favorites.v1',JSON.stringify(
        ['#bird/3950','#bird/3954','#family/Scolopacidae']))""")
    page.reload(wait_until='domcontentloaded')
    settings()
    genus = loc('input[name="sortOrder"][value="genus"]')
    popularity = loc('input[name="sortOrder"][value="popularity"]')
    assert genus.is_checked()
    popularity.tap()
    assert popularity.is_checked()
    assert loc('#settings > section:last-child > .sortOrder:last-child').count() == 1
    assert loc('#settings .legend, #settings details, #sortHint').count() == 0
    loc('#settingsBack').tap()
    loc('.sample').first.wait_for()
    assert page.evaluate("findBirds().every((b,i)=>b===sorted[i])")
    assert not workers
    settings()
    assert popularity.is_checked()
    assert loc('#usePlace').is_hidden()
    loc('#editPlace').tap()
    assert loc('#editPlace').get_attribute('aria-expanded') == 'true'
    assert loc('#placeDate').input_value() == '2026-02-07'
    assert loc('#placeTime').input_value() == '15:00'
    loc('#place').fill('94114')
    loc('#placeDate').fill('2026-12-28')
    loc('#placeTime').fill('08:37')
    loc('#usePlace button').tap()
    ready()
    assert total() == 388
    assert page.evaluate("""() => {
        const list=findBirds();
        return new Set(list.map(b=>nearby.rate(b.id))).size===3 &&
          list.every((b,i)=>!i||nearby.frequency(list[i-1].id).percent>=nearby.frequency(b.id).percent);
    }""")
    assert loc('.branch').evaluate_all("""rows=>rows.every(row=>{
        const first=findBirds().find(b=>b.order===row.dataset.key);
        return row.querySelector('.sample').getAttribute('href')==='#bird/'+first.id;
    })""")
    assert page.evaluate("""findBirds().every(b=>{
        const pct=nearby.frequency(b.id).percent;
        return nearby.rate(b.id)===(pct<1?'red':pct<5?'yellow':'green');
    })""")
    loc('#searchButton').tap()
    loc('#query').fill('godwit')
    assert not loc('[href="#bird/3950"]').count()
    page.wait_for_selector('[href="#bird/3954"] img[src$="147-01-0.webp"]')
    loc('#query').fill('')
    page.reload(wait_until='domcontentloaded')
    ready()
    assert len(workers) == 1
    assert popularity.is_checked()
    loc('#favoritesLink').tap()
    assert loc('.favorites .cardMain').evaluate_all("rows=>rows.map(a=>a.hash)") == [
        '#family/Scolopacidae', '#bird/3954']
    loc('#browseLink').tap()
    ready()
    loc('.branch[data-key="Anseriformes"] .branchTitle').tap()
    loc('.branch[data-key="Anatidae"] .branchTitle').tap()
    loc('.cardMain').first.wait_for()
    assert loc('.cardMain').evaluate_all("""cards=>cards.length>1&&cards.every((card,i,all)=>{
        const pct=c=>nearby.frequency(birds[c.dataset.i].id).percent;
        return !i||pct(all[i-1])>=pct(card);
    })""")
    settings()
    assert loc('#usePlace').is_hidden()
    assert loc('#placeSummary').inner_text() == 'San Francisco, CA 94114\nDec 28, 2026 · 8:37 AM'
    genus.tap()
    loc('#settingsBack').tap()
    loc('.cardMain').first.wait_for()
    assert page.evaluate("findBirds().every((b,i,list)=>!i||byGenus(list[i-1],b)<=0)")
    assert len(workers) == 1
    page.goto(url+'#bird/3950', wait_until='domcontentloaded')
    loc('#species .empty').wait_for()
    assert not loc('#viewer').count()
    loc('[data-act=close]').tap()
    ready()
    loc('#searchButton').tap()
    loc('#query').fill('Hudsonian Godwit')
    assert not loc('.sample').count()
    loc('#query').fill('')
    loc('#favoritesLink').tap()
    assert loc('#collection .card').count() == 2
    # Intercept the link locally. Even the filtered Hudsonian Godwit is a candidate.
    page.evaluate("window.open=url=>{window.link=url}")
    loc('#askFavorites').tap()
    prompt = page.evaluate("new URL(window.link).searchParams.get('q')")
    assert 'I’m near San Francisco, CA 94114 right now.' in prompt
    assert 'Hudsonian Godwit' in prompt and 'Marbled Godwit' in prompt and 'Family: Scolopacidae' in prompt
    assert not loc('[href="#bird/3950"]').count()
    loc('[href="#bird/3954"]').tap()
    assert loc('.tile strong').first.inner_text() == 'Nonbreeding adult'
    # One new worker starts on detail, before opening Distribution.
    page.wait_for_function("localStorage.getItem('fieldmark.scores.4.1.f0a2d36e.annual') !== null")
    assert len(workers) == 2
    loc('[data-act=distribution]').tap()
    loc('.yearReading').wait_for()
    assert loc('.yearBars i').count() == 48
    assert not loc('.yearChart :is(h2,button,small)').count()
    assert loc('.yearMonths span').count() == 12
    assert loc('.yearMonths .selected').inner_text() == 'Dec'
    assert '94114' not in loc('.yearChart').inner_text()
    track = loc('.seasonTrack').first
    def cursor():
        return track.evaluate("el=>parseFloat(getComputedStyle(el,'::after').left)/el.clientWidth")
    assert abs(cursor()-47.5/48) < .005
    assert loc('.yearReading span').inner_text() == 'Dec 22–31'
    assert loc('.yearReading strong').inner_text() == loc('.percent').inner_text()
    loc('.yearPlot input').press('ArrowLeft')
    assert loc('.yearReading span').inner_text() == 'Dec 15–21'
    assert abs(cursor()-46.5/48) < .005
    loc('[data-act=art]').tap()
    assert '94114' in loc('.scientific .localRate').get_attribute('aria-label')
    assert not loc('.profile .localRate').count()
    assert 0 < float(loc('.percent').inner_text().rstrip('%')) <= 100
    loc('.other').first.tap()
    loc('.askPair').tap()
    pair_prompt = page.evaluate("new URL(window.link).searchParams.get('q')")
    assert 'San Francisco, CA 94114' in pair_prompt and pair_prompt.count('- Species:')==2
    assert 'Marbled Godwit' in pair_prompt and 'Family:' not in pair_prompt
    loc('.dismiss').tap()
    assert loc('.tile .season[data-match=true]').count() == 1
    assert loc('.tile .season[data-match=false]').count() == 2
    loc('.tile').first.tap()
    assert loc('#caption .months [aria-current=true]').inner_text() == 'Dec'
    assert loc('#caption .season').inner_text() == 'In season · Oct–Mar'
    loc('#zoom [data-act=next]').tap()
    assert loc('#caption strong').inner_text() == 'Breeding adult'
    assert loc('#caption .season').get_attribute('data-match') == 'false'
    loc('[data-act=collapse]').tap()
    loc('.localRate').tap()
    loc('#editPlace').tap()
    assert loc('#placeTime').input_value() == '08:37'
    assert loc('#placeDate').input_value() == '2026-12-28'
    loc('#placeDate').fill('2026-05-09')
    loc('#usePlace button').tap()
    loc('#settings').wait_for(state='hidden')
    assert loc('.tile strong').first.inner_text() == 'Breeding adult'
    assert loc('.tile .season').first.inner_text() == 'In season · Apr–Sep'
    loc('[data-act=close]').tap()
    loc('#browseLink').tap()
    settings()
    loc('#editPlace').tap()
    loc('#placeDate').fill('2026-02-07')
    loc('#usePlace button').tap()
    ready()
    assert len(workers) == 2  # Both date changes came from the annual cache.
    settings()
    loc("#useDevice").tap()
    loc("#settings").wait_for(state="hidden")
    ready()
    assert loc('#locationButton span').inner_text() == 'Here & now'
    assert 'I’m near 37.76, -122.43 right now.' in page.evaluate('favoritesPrompt()')
    # Small steps accumulate from the last prediction. A return trip reuses the first.
    for lat, n in [(37.76004, 1), (37.83, 1), (37.91, 2), (37.76, 2)]:
        ctx.set_geolocation({"latitude": lat, "longitude": -122.43})
        page.reload(wait_until="domcontentloaded")
        ready()
        assert len(workers) == n + 1
    page.clock.set_fixed_time(datetime(2026, 2, 8, 15, tzinfo=timezone.utc))
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function("document.querySelector('#locationButton').title.includes('8–14')")
    ready()
    assert len(workers) == 3 and len(downloads) == 1
    red=loc('.sample .sizeBadge[data-rate="red"]').first
    thumbnail_colors=colors(red)
    loc('.sample:has(.sizeBadge[data-rate=red])').first.tap()
    assert colors(loc('.localRate .percent')) == thumbnail_colors
    assert 0.01 <= float(loc('.localRate .percent').inner_text().strip('<%')) <= 1
    loc('[data-act=photos]').tap()
    assert not loc('#viewer .sizeBadge').count()
    assert loc('.scientific .localRate + .sizeBadge').inner_text().endswith('″')
    assert loc('.scientific .sizeBadge').get_attribute('data-rate') == ''
    assert loc('.scientific .localRate').get_attribute('data-band') == 'red'
    loc('.localRate').tap()
    loc('#allCalifornia').tap()
    loc('#settings').wait_for(state='hidden')
    loc('[data-act=close]').tap()
    page.wait_for_selector('.sample')
    assert total() == 696
    loc('#favoritesLink').tap()
    assert loc('#collection .card').count() == 3
    assert 'I’m near' not in page.evaluate('favoritesPrompt()')
    assert not loc('.sizeBadge:not([data-rate=""])').count()
    assert page.evaluate("""!localStorage.getItem('fieldmark.location.v1') &&
        Object.keys(localStorage).every(k=>!k.startsWith('fieldmark.scores'))""")
    # Exercise the detail pill independently of the browse filter thresholds.
    page.goto(url+'#bird/4885', wait_until='domcontentloaded')
    loc('.profile .localRate').wait_for()
    assert not loc('.scientific .percent').count()
    assert loc('.scientific .sizeBadge').inner_text().endswith('″')
    palette = {}
    for pct, expected, color in [
        (0.0251, '0.025%', 'rgb(255, 217, 214)'), (0.99, '0.99%', 'rgb(255, 217, 214)'),
        (0.999, '<1.0%', 'rgb(255, 217, 214)'), (1, '1.0%', 'rgb(250, 241, 205)'),
        (4.9, '4.9%', 'rgb(250, 241, 205)'), (4.999, '<5.0%', 'rgb(250, 241, 205)'),
        (5, '5.0%', 'rgb(227, 242, 230)'), (28.86, '29%', 'rgb(227, 242, 230)')]:
        page.evaluate("""percent=>document.querySelector('.scientific').innerHTML=
            '<span class="latin">Recurvirostra americana</span>'+frequencyPill({percent,place:'94114',period:'Feb 8–14'})""",pct)
        pill=loc('.scientific .latin + .localRate .percent')
        assert pill.inner_text()==expected
        nearby_band = loc('.scientific .localRate').get_attribute('data-band')
        palette[nearby_band] = colors(pill)
        assert palette[nearby_band][1] == color
    page.goto(url+'#favorites',wait_until='domcontentloaded')
    # Exercise exact checklist boundaries separately from the model's natural output.
    ids = page.evaluate('''() => {
        const ids=birds.slice(0,4).map(b=>b.id);
        const scores=Object.fromEntries(birds.map(b=>[b.id,0]));
        const cutoff=1/(1+9*Math.exp(-2.5*Math.log10(.0001/.003)));
        const score=pct=>1/(1+9*Math.exp(-2.5*Math.log10(pct/.3)));
        [cutoff-1e-9,cutoff,score(1),score(5)].forEach((s,i)=>scores[ids[i]]=s);
        localStorage.setItem('fieldmark.location.v1',JSON.stringify({
          mode:'fixed',lat:37.76,lon:-122.43,date:'2026-02-08',time:'07:00'}));
        localStorage.setItem('fieldmark.scores.4.1.f0a2d36e',JSON.stringify([
          {lat:37.76,lon:-122.43,period:'2026-6',scores}]));
        return ids;
    }''')
    page.reload(wait_until='domcontentloaded')
    loc('#browseLink').tap()
    ready()
    page.wait_for_selector('.sample[data-index="2"]')
    assert total() == 3
    assert not loc(f'.sample[href="#bird/{ids[0]}"]').count()
    for bird, band in zip(ids[1:], ['red', 'yellow', 'green']):
        badge=loc(f'.sample[href="#bird/{bird}"] .sizeBadge')
        assert badge.get_attribute('data-rate') == band
        assert colors(badge) == palette[band]
    settings()
    popularity.tap()
    loc('#settingsBack').tap()
    ready()
    assert loc('.sample .sizeBadge').evaluate_all("els=>els.map(e=>e.dataset.rate)") == ['green', 'yellow', 'red']
    # A deliberate comparison jump can view a hidden species without
    # adding it back to the filtered checklist or disabling the model.
    loc(f'.sample[href="#bird/{ids[1]}"]').tap()
    loc('.other').first.tap()
    loc('.viewBird').tap()
    assert loc('#birdName').inner_text()=='Black-bellied Whistling-Duck'
    assert loc('.percent').inner_text()=='<0.01%'
    loc('[data-act=close]').tap()
    page.wait_for_url('**/#bird/'+str(ids[1]))
    loc('[data-act=close]').tap()
    ready()
    assert total()==3
    assert not errors, errors
    ctx.close()
    print('PASS sort preferences, thresholds, seasonal views, favorites, ZIP, GPS movement, reload, return trip, weekly rollover, colors and opt-out')


if __name__ == '__main__':
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=which('chromium'))
        exercise(browser, sys.argv[1] if len(sys.argv)>1 else 'http://localhost:8088/')
        browser.close()
