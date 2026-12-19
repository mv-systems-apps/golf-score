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
        await pg.click('#kopMenuAchter', position={'x': 200, 'y': 760}); await pg.wait_for_timeout(120)
        await pg.evaluate("() => finishActiveRound(null)"); await pg.wait_for_timeout(200)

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
        await pg.click('#kopMenuAchter', position={'x': 200, 'y': 760}); await pg.wait_for_timeout(120)
        await pg.evaluate("() => switchToPlayer(2)"); await pg.wait_for_timeout(200)
        await lang_indrukken(pg)
        check("bij speler 2 op het scherm: Oefenronde staat aan", await pg.evaluate("() => document.getElementById('kmOefen').checked"), True)
        await schakel(pg, 'kmOefen')
        check("vanaf speler 2 uit: beide rondes weer gewoon",
              await pg.evaluate("""() => { const s = loadSavedRounds(); const ids = [localStorage.getItem('golf_active_id'), String(game2Id)];
                 return ids.map(id => 'oefen' in s.find(x => String(x.id) === id)); }"""),
              [False, False])

        check("geen paginafouten", pf, [])
        await b.close()
    print('\nGEEN FOUTEN' if not fouten else f'\n{len(fouten)} FOUT(EN): ' + ', '.join(fouten))
    sys.exit(1 if fouten else 0)

asyncio.run(main())
