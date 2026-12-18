# ŽSK RSS – výsledky úplnej analýzy

- Dátum analýzy: 18. 12. 2026
- Vykonané na: H96 Max X3, Debian 13, ARM64, self-hosted runner `h96-max-x3`
- Workflow: [ZSK RSS Analysis](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/workflows/zsk-rss-analysis.yml)
- Posledný overený beh: [50381810395](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50381810395)
- Commit analyzátora: `0fbc131f9dd26d070fcfc597f4ce337f09369af0`
- Výstupný artefakt: `zsk-rss-analysis`, ID `17265065374`, uchovaný 30 dní

## Záver

RSS Žilinského samosprávneho kraja je z domáceho H96 runnera spoľahlivo dostupný a obsahuje plný text článkov. Je to použiteľný základ na denné sledovanie nových správ. HTML stránky sú naďalej obmedzené reCAPTCHA; RSS umožňuje pracovať s obsahom bez obchádzania ochrany.

## Rozsah a výsledky testu

Analyzátor preveril 16 URL variantov. Štrnásť feedov sa načítalo s HTTP 200 a dvom koncovým stránkam vrátil web HTTP 404, čo potvrdilo koniec stránkovania (nie chybu pripojenia).

| Zdroj | Výsledok |
|---|---:|
| Vyhľadávanie „Lietavska Lucka“, strana 1 | 10 položiek |
| Strana 2 | 10 položiek |
| Strana 3 | 10 položiek |
| Strana 4 | 2 položky |
| Strana 5 | HTTP 404 – koniec výsledkov |
| Vyhľadávanie „cement“, strana 1 | 10 položiek |
| Vyhľadávanie „cement“, strana 2 | 2 položky |
| Strana 3 | HTTP 404 – koniec výsledkov |
| `posts_per_rss=100` | Bez účinku, stále 10 položiek |
| Hlavný RSS | 10 najnovších položiek |
| RSS Aktuality | 10 najnovších položiek |

Spolu sa v 14 úspešne načítaných feedoch našlo 86 položiek pred deduplikáciou a 63 unikátnych položiek. Dvadsaťšesť unikátnych položiek obsahovalo presnú zmienku o Lietavskej Lúčke. Tieto počty sú výsledkom konkrétnych testovaných vyhľadávaní a feedov, nie tvrdením, že celý historický archív ŽSK má iba 63 článkov.

## Kľúčový nález – cementáreň v Lietavskej Lúčke

V RSS sa našiel jeden unikátny článok, ktorý výslovne spomína cementáreň v Lietavskej Lúčke:

**[Žilinský kraj má nových podpredsedov aj odborné komisie. Poslanci schválili podporu regiónov za takmer 400-tisíc eur](https://www.zilinskazupa.sk/zilinsky-kraj-ma-novych-podpredsedov-aj-odborne-komisie-poslanci-schvalili-podporu-regionov-za-takmer-400-tisic-eur/)**

- Dátum publikovania: 14. 12. 2026, 15:59 UTC
- Článok bol nájdený vyhľadávaním `cement`, `cementárne` a `prevádzkou cementárne`.
- Vyhľadávanie `cementáreň` (s diakritikou aj bez nej) ho nenašlo; tvar `cementárne` ho našiel.
- Štyri úspešné vyhľadávacie varianty odkazovali na ten istý článok, nejde teda o štyri samostatné správy.

### Čo ŽSK uvádza

Podľa článku vedenie ŽSK informovalo poslancov o prevádzke cementárne v Lietavskej Lúčke. Kraj:
- komunikuje s príslušnými štátnymi orgánmi a dotknutými samosprávami,
- zhromažďuje výsledky vykonaných meraní a kontrol,
- čaká na vyhodnotenie monitorovania kvality vonkajšieho ovzdušia od SHMÚ,
- deklaruje, že verejnosť bude informovať o výsledkoch a ďalšom postupe.

**Dôležité obmedzenie:** článok neuvádza namerané hodnoty, prípadné prekročenia limitov, závery kontrol ani termín zverejnenia výsledkov SHMÚ. Tieto informácie preto treba ďalej sledovať; nemožno z článku vyvodiť, že výsledky sú už známe alebo že bola potvrdená konkrétna úroveň znečistenia.

## Ďalšie súvisiace nálezy

- Hlavný RSS obsahuje článok z 16. 12. 2026 o fotografickej súťaži „Lepší svet – čistejšie ovzdušie“.
- RSS Aktuality obsahuje článok o výstave „Lepší svet – čistejšie ovzdušie“, ktorá sa venuje mobilite, vykurovaniu domácností, monitorovaniu kvality ovzdušia a vplyvu znečisteného ovzdušia na zdravie. Ide o všeobecnú environmentálnu tému, nie o správu o cementárni.
- V historických výsledkoch vyhľadávania sú aj dopravné, archívne a nesúvisiace položky. Samotné slovo `cement` môže zachytiť stavebné materiály alebo azbestocement; preto sa musí rozlišovať presná zmienka o cementárni.

## Odporúčanie pre monitoring

Pre pravidelnú kontrolu nových správ používať kombináciu:
1. hlavný RSS,
2. RSS Aktuality,
3. vyhľadávanie `Lietavska Lucka`,
4. vyhľadávanie `cement`,
5. vyhľadávanie `cementárne`,
6. vyhľadávanie `prevádzkou cementárne`.

Pri každom článku treba spracovať celý RSS obsah, deduplikovať podľa odkazu/GUID a sledovať najmä nové informácie o meraniach, kontrolách, SHMÚ, výsledkoch kvality ovzdušia a ďalšom postupe ŽSK.

## Technické poznámky

- RSS XML sa na H96 načítalo bez CAPTCHA.
- `posts_per_rss=100` neprekročilo limit 10 položiek na stránku; stránkovanie cez `paged=2,3,4` fungovalo.
- Vyhľadávanie „Lietavska Lucka“ vrátilo 32 záznamov na štyroch stranách; piata strana už neexistuje.
- Vyhľadávanie „cement“ vrátilo 12 záznamov na dvoch stranách; tretia strana už neexistuje.
- Dve HTTP 404 pri koncových stranách boli správne klasifikované ako koniec výsledkov. Ostatné testované feedy nemali chybu.
- Test neobchádzal reCAPTCHA ani inú ochranu webu.
