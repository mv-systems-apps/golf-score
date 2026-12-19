"""Snelmenu onder de kop (lang indrukken) en het zonnetje voor 'scherm blijft aan'.
- Lang indrukken op de kop opent het menu; de tik erna doet niets anders (geen agenda, geen
  ander scherm). Tikken naast het menu sluit het.
- Volgorde zoals in Instellingen: Donkere modus, Scherm aan houden, Slechtweer-modus, Putts
  bijhouden. Een schakelaar in het menu zet ook die in Instellingen, en andersom.
- Alleen tijdens een ronde: Qualifying en daaronder Oefenronde, voor de lopende ronde.
  Oefenronde aan: niet-qualifying (Qualifying vast uit); bij twee spelers voor beide rondes.
- Het zonnetje in de kop staat er alleen zolang het scherm echt aan blijft.
Het scherm zelf is hier niet te zien: een nagebootste navigator.wakeLock telt de sloten.
"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testdata import CLUBS, RONDES, app_url, SEED
from playwright.async_api import async_playwright

fouten = []
def check(naam, echt, verwacht):
    ok = echt == verwacht
    print(f"  {'ok  ' if ok else 'FOUT'} {naam}: {echt!r}" + ('' if ok else f" — verwacht {verwacht!r}"))
    if not ok: fouten.append(naam)

NEP_SLOT = """() => {
  window.__slot = {vast: 0};
  Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: {
    request: async (soort) => { window.__slot.vast++; const l = [];
      return { type: soort, released: false, addEventListener: (n, f) => { if (n === 'release') l.push(f); },
        release: async function() { if (this.released) return; this.released = true; window.__slot.vast--; l.forEach(f => f()); } }; } } });
}"""
MENU_OPEN = "() => !!document.getElementById('kopMenu') && !document.getElementById('kopMenu').classList.contains('hidden')"
RIJEN = "() => [...document.querySelectorAll('#kopMenu .km-rij')].filter(r => !r.classList.contains('hidden')).map(r => r.textContent.trim())"
SCHERM = "() => document.querySelector('.screen.active')?.id"
ZON = "() => { const z = document.getElementById('hdrSchermAan'); return !!z && !z.classList.contains('hidden') && !!z.offsetParent; }"
INSTELLINGEN_VOLGORDE = """() => { const namen = {themeToggle: 'Donkere modus', schermAanToggle: 'Scherm aan houden',
    badWeatherToggle: 'Slechtweer-modus', trackPuttsToggle: 'Putts bijhouden'};
  const alle = [...document.querySelectorAll('#settingsTabMain input[type=checkbox]')].map(c => c.id);
  return alle.filter(id => namen[id]).map(id => namen[id]); }"""

async def lang_indrukken(pg, sel='header', ms=650):
    box = await pg.locator(sel).first.bounding_box()
    x, y = box['x'] + box['width'] / 2, box['y'] + 12
    await pg.mouse.move(x, y); await pg.mouse.down(); await pg.wait_for_timeout(ms); await pg.mouse.up()
    await pg.wait_for_timeout(150)

async def schakel(pg, id_):
    await pg.click(f'label[for="{id_}"]'); await pg.wait_for_timeout(120)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 390, 'height': 820}, has_touch=False)
        pf = []; pg.on('pageerror', lambda e: pf.append(str(e)[:150]))
        await pg.goto(app_url()); await pg.evaluate(SEED, [CLUBS, RONDES])
        await pg.evaluate("() => localStorage.setItem('golf_scherm_aan', 'off')")
        await pg.reload(); await pg.wait_for_timeout(500)
        await pg.evaluate(NEP_SLOT)

        # zonder ronde
        await pg.evaluate("nav('stat')"); await pg.wait_for_timeout(150)
        await pg.click('header', position={'x': 30, 'y': 12}); await pg.wait_for_timeout(150)
        check("een gewone tik opent geen menu", await pg.evaluate(MENU_OPEN), False)
        await pg.evaluate("nav('stat')"); await pg.wait_for_timeout(150)
        await lang_indrukken(pg)
        check("lang indrukken: het menu is open", await pg.evaluate(MENU_OPEN), True)
        check("de tik na lang indrukken wisselt niet van scherm", await pg.evaluate(SCHERM), 'screen-stat')
        check("rand rondom: 2 px goud aan alle vier de kanten, alle hoeken rond", await pg.evaluate("""() => {
            const m = getComputedStyle(document.getElementById('kopMenu'));
            const p = document.createElement('div'); p.style.color = 'var(--gold)'; document.body.appendChild(p); const goud = getComputedStyle(p).color; p.remove();
            const kanten = ['Top', 'Right', 'Bottom', 'Left'].map(k => m['border' + k + 'Width'] === '2px' && m['border' + k + 'Color'] === goud);
            const hoeken = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map(h => parseFloat(m['border' + h + 'Radius']) > 0);
            return kanten.concat(hoeken).every(Boolean); }"""), True)
        check("zonder ronde: vier rijen, in de volgorde van Instellingen", await pg.evaluate(RIJEN),
              ['Donkere modus', 'Scherm aan houden', 'Slechtweer-modus', 'Putts bijhouden'])
        check("die volgorde staat ook zo in Instellingen", await pg.evaluate(INSTELLINGEN_VOLGORDE),
              ['Donkere modus', 'Scherm aan houden', 'Slechtweer-modus', 'Putts bijhouden'])

        # schakelaars lopen gelijk met Instellingen
        await schakel(pg, 'kmSlechtWeer')
        check("Slechtweer-modus via het menu: opgeslagen, Instellingen mee, toegepast",
              await pg.evaluate("() => [localStorage.getItem('golf_bad_weather'), document.getElementById('badWeatherToggle').checked, document.body.classList.contains('bad-weather')]"),
              ['on', True, True])
        licht = await pg.evaluate("() => document.documentElement.classList.contains('light-mode')")
        await schakel(pg, 'kmThema')
        check("Donkere modus via het menu omgezet: opgeslagen, toegepast, Instellingen mee",
              await pg.evaluate("() => [localStorage.getItem('golf_theme'), document.documentElement.classList.contains('light-mode'), document.getElementById('themeToggle').checked]"),
              ['dark' if licht else 'light', not licht, licht])
        await schakel(pg, 'kmThema')
        voor = await pg.evaluate("() => localStorage.getItem('golf_track_putts')")
        await schakel(pg, 'kmPutts')
        na = await pg.evaluate("() => [localStorage.getItem('golf_track_putts'), document.getElementById('trackPuttsToggle').checked]")
        check("Putts bijhouden via het menu: omgezet, Instellingen mee", na, ['off' if voor == 'on' else 'on', voor != 'on'])
        await schakel(pg, 'kmPutts')
        await schakel(pg, 'kmSchermAan')
        check("Scherm aan houden via het menu: aan, Instellingen mee",
              await pg.evaluate("() => [localStorage.getItem('golf_scherm_aan'), document.getElementById('schermAanToggle').checked]"), ['on', True])
        await pg.click('#kopMenuAchter', position={'x': 200, 'y': 760}); await pg.wait_for_timeout(120)
        check("tik naast het menu: dicht", await pg.evaluate(MENU_OPEN), False)
        # met het menu open: een tik op de tabbalk sluit alleen het menu
        await lang_indrukken(pg)
        await pg.mouse.click(*await pg.evaluate("() => { const r = document.getElementById('tab-club').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"))
        await pg.wait_for_timeout(150)
        check("menu open, tik op een tab: menu dicht, zelfde scherm", [await pg.evaluate(MENU_OPEN), await pg.evaluate(SCHERM)], [False, 'screen-stat'])
        await lang_indrukken(pg); await pg.evaluate("nav('club')"); await pg.wait_for_timeout(100)
        check("wisselen van scherm sluit het menu", await pg.evaluate(MENU_OPEN), False)
        await pg.evaluate("nav('stat')"); await pg.wait_for_timeout(100)
        # andersom: Instellingen gewijzigd, het menu laat de nieuwe stand zien
        await pg.evaluate("() => { const c = document.getElementById('badWeatherToggle'); c.checked = false; c.dispatchEvent(new Event('change')); }")
        await lang_indrukken(pg)
        check("in Instellingen uitgezet: het menu toont uit", await pg.evaluate("() => document.getElementById('kmSlechtWeer').checked"), False)
        await pg.click('#kopMenuAchter', position={'x': 200, 'y': 760}); await pg.wait_for_timeout(120)
        check("scherm aan zonder ronde: geen zonnetje", await pg.evaluate(ZON), False)

        # een ronde starten (scherm aan staat al aan)
        await pg.evaluate("nav('setup')"); await pg.click('#startRoundBtn'); await pg.wait_for_timeout(350)
        await pg.evaluate("() => { const b = document.getElementById('confirmModalBtn'); if (b && !document.getElementById('confirmModal').classList.contains('hidden')) b.click(); }")
        await pg.wait_for_timeout(400)
        check("tijdens de ronde op het scorescherm: het zonnetje, één slot", [await pg.evaluate(ZON), await pg.evaluate("() => window.__slot.vast")], [True, 1])
        await pg.evaluate("nav('stat')"); await pg.wait_for_timeout(150)
        check("op een ander scherm: geen slot, geen zonnetje", [await pg.evaluate(ZON), await pg.evaluate("() => window.__slot.vast")], [False, 0])
        await pg.evaluate("nav('score')"); await pg.wait_for_timeout(200)
        await lang_indrukken(pg)
        check("tijdens de ronde: Qualifying en Oefenronde onderaan", await pg.evaluate(RIJEN),
              ['Donkere modus', 'Scherm aan houden', 'Slechtweer-modus', 'Putts bijhouden', 'Qualifying', 'Oefenronde'])
        await schakel(pg, 'kmOefen')
        check("Oefenronde aan: lopend en opgeslagen een oefenronde, niet-qualifying, Qualifying vast uit",
              await pg.evaluate("""() => { const r = loadSavedRounds().find(x => String(x.id) === String(game.id));
                 const q = document.getElementById('kmQualifying'); return [game.oefen === true, !!game.qualifying, r.oefen === true, r.qualifying, q.checked, q.disabled]; }"""),
              [True, False, True, False, False, True])
        await schakel(pg, 'kmOefen')
        check("Oefenronde uit: gewone niet-qualifying ronde", await pg.evaluate("() => { const r = loadSavedRounds().find(x => String(x.id) === String(game.id)); return [game.oefen === true, 'oefen' in r, r.qualifying, document.getElementById('kmQualifying').disabled]; }"),
              [False, False, False, False])
        await schakel(pg, 'kmQualifying')
        check("Qualifying aan: lopend en opgeslagen", await pg.evaluate("() => [!!game.qualifying, loadSavedRounds().find(x => String(x.id) === String(game.id)).qualifying]"), [True, True])
        await schakel(pg, 'kmSchermAan')
        check("Scherm aan uit via het menu tijdens de ronde: slot eraf, geen zonnetje", [await pg.evaluate(ZON), await pg.evaluate("() => window.__slot.vast")], [False, 0])
        await pg.evaluate("() => finishActiveRound(null)"); await pg.wait_for_timeout(200)
        check("pauzeren sluit het menu", await pg.evaluate(MENU_OPEN), False)

        # twee spelers: Oefenronde geldt voor beide rondes
        await pg.evaluate("""() => { nav('setup'); if (document.getElementById('iName2').offsetParent === null) togglePlayer2();
            const n = document.getElementById('iName2'); n.value = 'Medespeler'; n.dispatchEvent(new Event('input'));
            const h = document.getElementById('iHcp2'); h.value = '20.0'; h.dispatchEvent(new Event('blur'));
            const t = document.getElementById('iTime'); t.value = '07:31'; t.dispatchEvent(new Event('change')); t.dispatchEvent(new Event('input')); }""")
        await pg.wait_for_timeout(200)
        await pg.click('#startRoundBtn'); await pg.wait_for_timeout(350)
        await pg.evaluate("() => { const b = document.getElementById('confirmModalBtn'); if (b && !document.getElementById('confirmModal').classList.contains('hidden')) b.click(); }")
        await pg.wait_for_timeout(400)
        if not await pg.evaluate("() => !!game2Id"):
            print('   melding:', await pg.evaluate("() => [...document.querySelectorAll('.modal:not(.hidden), [id$=Modal]:not(.hidden)')].map(m => m.id + ': ' + m.textContent.trim().slice(0, 120))"),
                  await pg.evaluate("() => [document.getElementById('iName2').value, document.getElementById('iHcp2').value, game.started]"))
        check("twee spelers gestart", await pg.evaluate("() => !!game2Id"), True)
        await lang_indrukken(pg)
        await schakel(pg, 'kmOefen')
        check("twee spelers, Oefenronde aan: beide rondes oefenronde en niet-qualifying",
              await pg.evaluate("""() => { const s = loadSavedRounds(); const ids = [localStorage.getItem('golf_active_id'), String(game2Id)];
                 return ids.map(id => { const r = s.find(x => String(x.id) === id); return [r.oefen === true, r.qualifying]; }); }"""),
              [[True, False], [True, False]])
        await pg.evaluate("() => switchToPlayer(2)"); await pg.wait_for_timeout(200)
        check("wisselen van speler sluit het menu", await pg.evaluate(MENU_OPEN), False)
        await lang_indrukken(pg)
        check("bij speler 2 op het scherm: Oefenronde staat aan", await pg.evaluate("() => document.getElementById('kmOefen').checked"), True)
        await schakel(pg, 'kmOefen')
        check("vanaf speler 2 uit: beide rondes weer gewoon",
              await pg.evaluate("""() => { const s = loadSavedRounds(); const ids = [localStorage.getItem('golf_active_id'), String(game2Id)];
                 return ids.map(id => 'oefen' in s.find(x => String(x.id) === id)); }"""),
              [False, False])

        # Escape sluit het menu; het is een groep schakelaars (geen 'menu' zonder menu-items)
        if not await pg.evaluate(MENU_OPEN): await lang_indrukken(pg)
        check("het menu is een groep schakelaars met een naam", await pg.evaluate("() => [document.getElementById('kopMenu').getAttribute('role'), document.getElementById('kopMenu').getAttribute('aria-label')]"), ['group', 'Snelmenu'])
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
        check("Escape sluit het menu", await pg.evaluate(MENU_OPEN), False)

        # opslag vol: de wijziging blijft ongedaan (ook in het geheugen), met een melding
        STAND2 = """() => { const s = loadSavedRounds(); const ids = [localStorage.getItem('golf_active_id'), String(game2Id)];
           return [game.oefen === true, !!game.qualifying].concat(ids.map(id => { const r = s.find(x => String(x.id) === id); return [r.oefen === true, !!r.qualifying]; })); }"""
        VOL = """(aan) => { if (!window.__echtSet) window.__echtSet = Storage.prototype.setItem;
           Storage.prototype.setItem = aan ? function(k, v) { if (k === 'golf_rounds') throw new DOMException('vol', 'QuotaExceededError'); return window.__echtSet.call(this, k, v); } : window.__echtSet; }"""
        MELDING = "() => { const m = document.getElementById('confirmModal'); return !!m && !m.classList.contains('hidden') && /niet opgeslagen/i.test(m.textContent); }"
        SLUIT = "() => { const b = [document.getElementById('confirmModalCancelBtn'), document.getElementById('confirmModalBtn')].find(k => k && k.offsetParent); if (b) b.click(); }"
        if not await pg.evaluate(MENU_OPEN): await lang_indrukken(pg)
        voor = await pg.evaluate(STAND2)
        await pg.evaluate(VOL, True)
        await schakel(pg, 'kmOefen')
        check("opslag vol, Oefenronde bij twee spelers: beide rondes ongewijzigd", await pg.evaluate(STAND2), voor)
        check("opslag vol: melding 'niet opgeslagen'", await pg.evaluate(MELDING), True)
        await pg.evaluate(SLUIT); await pg.wait_for_timeout(150)
        if not await pg.evaluate(MENU_OPEN): await lang_indrukken(pg)
        await schakel(pg, 'kmQualifying')
        check("opslag vol, Qualifying: ongewijzigd, ook in het geheugen", await pg.evaluate(STAND2), voor)
        check("opslag vol, Qualifying: melding en de schakelaar terug", [await pg.evaluate(MELDING), await pg.evaluate("() => document.getElementById('kmQualifying').checked")], [True, voor[1]])
        await pg.evaluate(SLUIT); await pg.evaluate(VOL, False); await pg.wait_for_timeout(150)

        # met de vinger: het loslaten van het lang indrukken sluit het menu niet; een nieuwe tik ernaast wel
        ctx = await b.new_context(viewport={'width': 390, 'height': 820}, has_touch=True, is_mobile=True)
        tp = await ctx.new_page(); tp.on('pageerror', lambda e: pf.append(str(e)[:150]))
        await tp.goto(app_url()); await tp.evaluate(SEED, [CLUBS, RONDES]); await tp.reload(); await tp.wait_for_timeout(500)
        cdp = await ctx.new_cdp_session(tp)
        async def vinger(x, y, ms):
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
            await tp.wait_for_timeout(ms)
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            await tp.wait_for_timeout(250)
        await vinger(60, 14, 700)
        check("vinger: na loslaten van lang indrukken is het menu nog open", await tp.evaluate(MENU_OPEN), True)
        await vinger(200, 700, 60)
        check("vinger: een tik naast het menu sluit het", await tp.evaluate(MENU_OPEN), False)
        # vegen over het open menu wisselt niet van tabblad (veeg nagebootst met TouchEvents)
        VEEG = """() => { const el = kopMenuOpen() ? document.elementFromPoint(330, 650) : document.querySelector('.screen.active');   // zonder menu: niet op een grafiek (die heeft eigen vegen)
          const t = (x) => new Touch({identifier: 1, target: el, clientX: x, clientY: 650});
          el.dispatchEvent(new TouchEvent('touchstart', {bubbles: true, touches: [t(330)], changedTouches: [t(330)]}));
          el.dispatchEvent(new TouchEvent('touchend', {bubbles: true, touches: [], changedTouches: [t(110)]}));
          return document.querySelector('.screen.active').id; }"""
        await tp.evaluate("nav('stat')"); await tp.wait_for_timeout(150)
        await vinger(60, 14, 700)
        check("vinger: vegen over het open menu wisselt niet van scherm", await tp.evaluate(VEEG), 'screen-stat')
        await tp.evaluate("sluitKopMenu()")
        check("vinger: zonder menu wisselt dezelfde veeg wel van scherm (controle op de test)", await tp.evaluate(VEEG) != 'screen-stat', True)
        await ctx.close()

        # liggend (in de browser): het menu past tussen kop en tabbalk en scrollt; draaien sluit het
        lp = await b.new_page(viewport={'width': 820, 'height': 390}); lp.on('pageerror', lambda e: pf.append(str(e)[:150]))
        await lp.goto(app_url()); await lp.evaluate(SEED, [CLUBS, RONDES]); await lp.reload(); await lp.wait_for_timeout(500)
        await lp.evaluate("nav('setup')"); await lp.evaluate("() => document.getElementById('startRoundBtn').click()"); await lp.wait_for_timeout(350)
        await lp.evaluate("() => { const b = document.getElementById('confirmModalBtn'); if (b && !document.getElementById('confirmModal').classList.contains('hidden')) b.click(); }")
        await lp.wait_for_timeout(400)
        await lp.evaluate("wisselKopMenu()"); await lp.wait_for_timeout(150)
        check("liggend: het menu eindigt boven de tabbalk", await lp.evaluate("() => document.getElementById('kopMenu').getBoundingClientRect().bottom <= document.querySelector('.tabs').getBoundingClientRect().top"), True)
        check("liggend: Oefenronde bereikbaar door te scrollen", await lp.evaluate("""() => { const m = document.getElementById('kopMenu'); m.scrollTop = m.scrollHeight;
            const r = document.getElementById('kmOefen').closest('.km-rij').getBoundingClientRect(); return r.bottom <= m.getBoundingClientRect().bottom + 1 && r.top >= m.getBoundingClientRect().top - 1; }"""), True)
        await lp.set_viewport_size({'width': 820, 'height': 360}); await lp.wait_for_timeout(150)
        check("alleen een andere hoogte (adresbalk): menu blijft open", await lp.evaluate(MENU_OPEN), True)
        await lp.set_viewport_size({'width': 390, 'height': 820}); await lp.wait_for_timeout(150)
        check("draaien naar staand: menu dicht", await lp.evaluate(MENU_OPEN), False)
        await lp.close()

        check("geen paginafouten", pf, [])
        await b.close()
    print('\nGEEN FOUTEN' if not fouten else f'\n{len(fouten)} FOUT(EN): ' + ', '.join(fouten))
    sys.exit(1 if fouten else 0)

asyncio.run(main())
