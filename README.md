# Hulladéknaptár – Home Assistant

A [VERTIKAL Group hulladéknaptára](https://ugyfelszolgalat-vertikalgroup.hu/hulladeknaptar) (MOHU) a Home Assistantban: mikor
és mit visznek legközelebb, emlékeztetővel és kártyával.

![A kártya sötét és világos témával](docs/card.webp)

## Hol működik?

A naptárban szereplő településeken: Csomád, Csörög, Erdőkertes, Gödöllő, Keszeg, Kisnémedi, Kosd, Őrbottyán, Penc, Rád, Szada,
Sződ, Sződliget, Törökbálint, Vác, Vácduka, Vácegres, Váchartyán, Vácrátót és Veresegyház. A listát mindig a naptárból olvassa.

## Telepítés

1. HACS → ⋮ → *Egyéni tárolók* → add hozzá ennek a repónak a címét *Integráció* típussal, majd töltsd le. Újabb Home
   Assistantban a HACS helyén a beépített *Marketplace* van: ott ugyanígy működik, de egyéni tárolóhoz előbb a GitHubot
   is csatlakoztatni kell.
2. Indítsd újra a Home Assistantot.
3. *Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Hulladéknaptár.* Válaszd ki a települést (Gödöllőn,
   Őrbottyánban, Törökbálinton, Vácon és Veresegyházon az utcát is), majd az emlékeztetőket.
4. Frissítsd az oldalt, és add hozzá az irányítópulthoz a *Hulladéknaptár* kártyát.

Több helyet is felvehetsz. Az emlékeztetők később az integráció *Beállítás* gombjával módosíthatók.

## Mit ad?

- **Szenzorok:** a következő szállítás, az egyes fajták következő napja, az utolsó szinkron ideje.
- **Naptár** a szállítási napokkal.
- **Emlékeztetők:** előző este (18:00) és a szállítás reggelén (4:45), a kiválasztott eszközökre. Eszköz nélkül a Home
  Assistantban jelenik meg az értesítés.
- **Kártya**, külön telepítés nélkül. Yamlben:

```yaml
type: custom:hulladeknaptar-card
entity: sensor.hulladek_erdokertes_kovetkezo_szallitas
show_picture: true # kép
show_list: true # fajtánkénti napok
picture_mode: auto # auto (a témához igazodik) | sun (napállás szerint) | day | night
```

## Ha a forrás nem érhető el

Az integráció a teljes naptárfájlt elmenti a Home Assistantban. 12 óránként megkérdezi a szervert, változott-e, és csak akkor
tölti le újra. Ha a forrás nem elérhető, vagy letiltották, a mentett naptárral megy tovább, óránként újra próbálkozik, a kártya
pedig kiírja, mikor volt az utolsó sikeres szinkron. A következő évi fájlt decembertől keresi.

## Jó tudni

Nem hivatalos projekt, nincs kapcsolatban a VERTIKAL Grouppal vagy a MOHU-val. A naptár az ő adatuk; eltérés esetén az ő
[oldaluk](https://ugyfelszolgalat-vertikalgroup.hu/hulladeknaptar) a mérvadó.

A kód és a képek [MIT licenc](LICENSE) alatt használhatók; ez a naptár adataira nem vonatkozik. A képen látható SULO a
gyártó védjegye; a projektnek a céghez sincs köze.

## Development

```bash
uv venv --python 3.14 && uv pip install -r requirements-test.txt
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest
```

If the tests stop with an error about `habluetooth`, install the version in Home Assistant's `package_constraints.txt`, as
[the workflow](.github/workflows/check.yml) does.

The pictures are rendered with Blender: see the head of [`truck.py`](tools/pictures/truck.py).
