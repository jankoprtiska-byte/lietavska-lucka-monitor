# Stav a odovzdávacie informácie projektu

> **Účel dokumentu:** Toto je hlavný priebežne aktualizovaný prehľad projektu. Má umožniť pokračovať v práci aj po strate pôvodnej konverzácie a slúžiť ako vstupný dokument pre nových spolupracovníkov.
>
> **Posledná aktualizácia:** 17. 12. 2026  
> **Repozitár:** `jankoprtiska-byte/lietavska-lucka-monitor`  
> **Stav:** prípravná a diagnostická fáza; denný monitoring ešte nie je nasadený.

---

## 1. Cieľ projektu

Vybudovať spoľahlivý systém na sledovanie nových informácií a dokumentov, ktoré sa týkajú obce Lietavská Lúčka, a relevantných informácií Žilinského samosprávneho kraja (ŽSK), najmä v súvislosti s plánovanou cementárňou v Lietavskej Lúčke.

Systém má:

1. pravidelne kontrolovať určené zdroje,
2. rozpoznávať nové alebo zmenené oznamy, úradné záznamy a dokumenty,
3. sťahovať a archivovať dostupné prílohy,
4. spracúvať text PDF a skenovaných dokumentov vrátane OCR,
5. uchovávať prehľad o úplnosti, chybách a nedostupných zdrojoch,
6. vytvárať prehľad zmien od posledného úspešného behu,
7. poskytovať štruktúrované výstupy, ktoré možno použiť v samostatnej rannej úlohe ChatGPT.

Dôležitý princíp: **nájdený odkaz nie je to isté ako stiahnutý dokument a stiahnutý dokument nie je to isté ako kompletne spracovaný text.** Tieto stavy treba evidovať oddelene.

## 2. Architektúra a hranice projektu

- Tento repozitár je dátovým, archívnym a monitorovacím projektom.
- Samotná ranná úloha „Ranný prehľad – Lietavská Lúčka“ beží v ChatGPT. Tento repozitár nie je jej backendom.
- Výstupy z repozitára majú byť v budúcnosti dostupné rannej úlohe ako overiteľný zdroj zmien a dokumentov.
- Repozitár je oddelený od `jankoprtiska-byte/ranna-uloha-data`. Nesmie meniť jeho súbory ani preberať jeho úlohy.
- Samostatný Google Apps Script vytvorený počas testovania slúžil len na experimenty so sťahovaním a OCR PDF. Nie je súčasťou produkčnej architektúry rannej úlohy.

## 3. Sledované zdroje

| Zdroj | Čo sledujeme | Poznámka |
|---|---|---|
| [eSMAO – Novinky](https://lietavska-lucka.esmao.sk/cms/novinky) | Nové obecné príspevky | Dostupné alternatívnymi priamymi postupmi; historický archív bol mapovaný. |
| [eSMAO – Úradná tabuľa](https://lietavska-lucka.esmao.sk/edem/uradna-tabula/zoznam) | Zverejnené úradné dokumenty a prílohy | Získané záznamy a prílohy sú evidované v dátových výstupoch. |
| [Oficiálny web obce](https://lietavskalucka.sk/) | Oznamy, úradná tabuľa, zasadnutia OZ a ďalšie sekcie | Časť stránok blokuje hCaptcha; nemožno tvrdiť, že obsah webu je kompletne pokrytý. |
| [Žilinský samosprávny kraj](https://zilinskazupa.sk/) | Nové príspevky týkajúce sa cementárne Lietavská Lúčka | Denné automatické sledovanie ešte treba dokončiť a otestovať. |
| Internet Archive / Wayback Machine | Historické snímky stránok a dokumentov | Doplnkový archívny zdroj, nie záruka úplnosti. |

Pri ďalšom rozširovaní zdrojov treba zaznamenať presnú URL, účel, spôsob prístupu, posledný úspešný test a známe obmedzenia.

## 4. Čo je už urobené

### 4.1 eSMAO

Podľa diagnostických výstupov z 17. 12. 2026:

- 197 položiek aktuálnej úradnej tabule.
- 9 aktuálnych noviniek.
- Spolu 227 stiahnutých príloh (226 PDF a 1 príloha iného typu).
- OCR inventár uvádza 41 úloh a 99 strán; všetky evidované OCR úlohy boli označené ako úspešné, bez evidovaných chýb alebo čiastočných výstupov.
- Historický archív noviniek za rok 2026 obsahuje 113 jedinečných záznamov.
- Historické vyhľadávanie používalo 16 dátumových dotazov s rekurzívnym delením rozsahov pri väčšom počte výsledkov.
- Pri porovnaní so 14 oficiálnymi príspevkami bolo 8 presných zhôd, 2 pravdepodobné zhody, 2 podobné názvy s iným dátumom a 2 záznamy sa nenašli.

**Interpretácia:** eSMAO je zatiaľ najlepšie pokrytý a najpraktickejší zdroj. Pred produkčným nasadením treba ešte zabezpečiť opakovateľný denný beh, kontrolu zmien a stabilný archívny register.

### 4.2 Oficiálny web obce

Diagnostika inventára webu z 17. 12. 2026:

- Sitemap objavila 100 stránok.
- Obsah sa podarilo získať pre 25 stránok.
- 75 stránok narazilo na hCaptcha alebo inú prekážku prístupu.
- Z dostupných stránok bolo identifikovaných 359 odkazov na pomocné dokumenty, z toho 358 jedinečných.
- Wayback inventár obsahoval 315 snímok.
- Boli identifikované aj ďalšie sekcie a registre, napríklad Starosta, Hlavná kontrolórka, Tlačivá, Projekty, Referendum 2026, Faktúry Domu kultúry, Podlimitné zákazky a Štatút obce.

**Interpretácia:** web je zmapovaný len čiastočne. Zoznam URL a odkazov nemožno zamieňať za stiahnutý a spracovaný obsah. hCaptcha sa nemá obchádzať; treba používať povolené priame zdroje, RSS, verejné exporty, Wayback alebo manuálne dodané dokumenty.

### 4.3 Zasadnutia obecného zastupiteľstva

- Pre rok 2026 bolo namapovaných 25 PDF dokumentov.
- Textová kontrola a úplnosť spracovania nie sú pri všetkých dokumentoch uzavreté.
- Evidencia obsahuje 25 pokusov o spracovanie; úplné textové výstupy zatiaľ neboli spoľahlivo potvrdené pre celý súbor dokumentov.
- V predchádzajúcich kontrolách bolo 8 dokumentov označených ako textovo overené a 17 ako neoverené. Tento údaj treba pri ďalšom audite zjednotiť s definíciou „kompletný textový výstup“.
- Východiskový obsahový baseline zasadnutí ešte nie je vytvorený.

**Ďalší cieľ:** dokončiť spracovanie dokumentov za rok 2026, vyhodnotiť kvalitu textu/OCR, označiť neúplné strany a až potom vytvoriť baseline.

### 4.4 Zmluvy, faktúry a objednávky

Doterajšie diagnostické inventáre uvádzajú:

- Zmluvy: oficiálny index približne 1 177 záznamov. Priamy automatizovaný prístup bol obmedzený hCaptcha. Alternatívny CRZ mirror obsahoval 408 záznamov za obdobie 2024 až 8. 12. 2026; otvorený CRZ export je širší dataset, nie však náhrada všetkých obecných registrov.
- Faktúry: index približne 5 975 záznamov, posledný viditeľný dátum 27. 11. 2026, približne 239 strán.
- Objednávky: index približne 2 006 záznamov, posledný viditeľný dátum 27. 11. 2026.
- Pri faktúrach a objednávkach nebola úplnosť priameho automatizovaného sťahovania potvrdená; viaceré prístupy narážali na hCaptcha. eSMAO objednávkový zdroj neposkytol použiteľný úplný feed.

**Interpretácia:** ide o inventárne počty a čiastočné alternatívne zdroje, nie o potvrdený kompletný archív všetkých zmlúv, faktúr a objednávok.

## 5. GitHub Actions – aktuálny stav

Pri čistení repozitára bolo odstránených 28 jednorazových diagnostických workflow. Zostalo 12 workflow:

- `council-2026-archive.yml`
- `council-2026-map.yml`
- `council-document-audit.yml`
- `council-wayback-availability.yml`
- `esmao-news-archive-audit.yml`
- `municipality-discovery.yml`
- `portal-test.yml`
- `pravenec-forms-mirror-audit.yml`
- `tuzina-forms-mirror-audit.yml`
- `wayback-auxiliary-documents-probe.yml`
- `wayback-auxiliary-format-probe.yml`
- `wayback-document-extract.yml`

Pri poslednej kontrole nemal žiadny z týchto workflow nastavené denné plánované spúšťanie (`schedule`). Niektoré môžu byť stále len diagnostické. Pred ich odstránením treba skontrolovať obsah, výstupy a závislosti.

**Záver:** GitHub Actions zatiaľ nepredstavujú hotový denný monitorovací systém.

## 6. Firecrawl – rozhodnutie

Firecrawl sa nemá používať ako hlavný produkčný crawler tohto projektu.

Dôvod: pri poslednom crawle sitemap sa z 100 stránok podarilo získať obsah len z 25; 75 stránok bolo blokovaných hCaptcha. Spotreba kreditov preto nebola primeraná získanému výsledku.

Preferovaný smer:

1. pri dostupných HTML stránkach použiť priame HTTP požiadavky a parsovanie (napr. Python Requests + BeautifulSoup),
2. využívať RSS a verejné dátové endpointy, ak existujú,
3. PDF/DOCX sťahovať priamo a spracovávať lokálnymi knižnicami,
4. OCR vykonávať lokálne alebo vhodným dostupným nástrojom,
5. Wayback a vyhľadávacie indexy používať ako doplnkové zdroje,
6. hCaptcha neobchádzať; blokované zdroje označiť ako nedostupné a riešiť alternatívnou cestou.

## 7. Bezpečnosť a citlivé údaje

- Dňa 17. 12. 2026 GitHub Secret Scanning upozornil na reťazec rozpoznaný ako Google API key v historickom diagnostickom JSON súbore.
- Kontrola ukázala, že hodnota pochádzala z HTML zdrojového kódu oficiálneho obecného webu, z obrázka mapy polohy obecného úradu (Google Maps integrácia).
- Diagnostický JSON bol odstránený z aktuálnej vetvy `main`.
- **Upozornenie:** odstránenie súboru z aktuálnej vetvy neodstránilo hodnotu zo staršej Git histórie. Vlastníctvo Google Cloud projektu ani obmedzenia kľúča neboli overené. Kľúč sa preto nemá označovať za zneplatnený ani bezpečnostný alert za definitívne vyriešený.
- Predpoklad je, že ide o kľúč používaný mapovou integráciou obecného webu; technický správca webu by mal potvrdiť vlastníctvo a obmedzenia. Keďže ide o mapu, zatiaľ sa nebude svojvoľne odvolávať, aby sa nespôsobila jej nefunkčnosť.
- Do repozitára nikdy nevkladať API kľúče, tokeny, heslá ani iné tajomstvá. Pred uložením diagnostických výstupov kontrolovať obsah na takéto hodnoty.

## 8. Čo ešte treba urobiť – pracovný plán

### Priorita 1 – dokončiť a zjednotiť archív obce

- [ ] Vytvoriť centrálny register všetkých nájdených položiek a dokumentov.
- [ ] Pri každej položke evidovať zdroj, URL, dátum, názov, typ, stav stiahnutia, stav extrakcie/OCR a prípadnú chybu.
- [ ] Dokončiť spracovanie 25 namapovaných PDF zo zasadnutí OZ za rok 2026.
- [ ] Overiť úplnosť strán a kvalitu textu; pri skenoch uviesť OCR a prípadné nečitateľné strany.
- [ ] Rozlíšiť trvalé súbory v repozitári od dočasných GitHub Actions artifacts.
- [ ] Vytvoriť baseline až po kontrole úplnosti a uložiť jeho dátum a rozsah.

### Priorita 2 – denné sledovanie zdrojov

- [ ] Navrhnúť a otestovať priamy monitoring eSMAO noviniek a úradnej tabule.
- [ ] Dokončiť monitoring dostupných sekcií oficiálneho webu obce.
- [ ] Dokončiť dennú kontrolu webu ŽSK na nové príspevky o cementárni Lietavská Lúčka.
- [ ] Nastaviť plánované spúšťanie až po úspešnom opakovanom testovaní.
- [ ] Pri neúspešnom alebo neúplnom behu neposúvať baseline.
- [ ] V každom behu zaznamenať čas, kontrolované zdroje, nové položky, chyby a stav úplnosti.

### Priorita 3 – výstup pre ranný prehľad

- [ ] Definovať stabilný JSON výstup so zoznamom nových a zmenených položiek.
- [ ] Pri každej položke pridať priamy odkaz na pôvodný zdroj a podľa možnosti na archivovaný dokument.
- [ ] Oddeliť nové položky od zmien už známych položiek.
- [ ] Uvádzať aj stav pokrytia a prípadné výpadky zdrojov.
- [ ] Otestovať, ako bude ranná úloha ChatGPT tento výstup načítavať a interpretovať.

### Priorita 4 – upratať zostávajúce workflow

- [ ] Skontrolovať všetkých 12 zostávajúcich workflow.
- [ ] Roztriediť ich na potrebné archivačné úlohy, jednorazové diagnostiky a zastarané experimenty.
- [ ] Odstrániť len tie, pri ktorých je potvrdené, že už nie sú potrebné.
- [ ] Zjednotiť názvy, popisy a spôsob ukladania výstupov.

## 9. Pravidlá pre vytváranie baseline a vyhodnocovanie zmien

1. Baseline vytvoriť až po úspešnom a dostatočne úplnom prvom zbere.
2. Pri neúplnom behu baseline neposúvať.
3. Nové záznamy porovnávať podľa stabilného identifikátora; ak neexistuje, použiť kombináciu zdroja, URL, názvu a dátumu.
4. Zmenu názvu alebo metadát nevyhodnotiť automaticky ako nový dokument, kým sa neoverí obsah.
5. Každú nedostupnú stránku, prílohu alebo chybu OCR evidovať samostatne.
6. V reporte jasne odlišovať „nenašlo sa nič nové“ od „zdroj sa nepodarilo skontrolovať“.

## 10. Dôležité dátové výstupy

V priečinku `data/` sa nachádzajú JSON inventáre, výsledky diagnostiky, OCR výstupy a ďalšie pracovné dáta. Medzi dôležité výstupy identifikované pri audite patria:

- `coverage_status_2026-12-17.json` – súhrn pokrytia zdrojov a stavu spracovania.
- `official_site_page_inventory_2026-12-17.json` – inventár stránok oficiálneho webu.
- `council_2026_text.json` – evidencia pokusov o získanie textu zo zasadnutí OZ.
- `wayback_extractions/` – textové výstupy získané z historických snímok.

Pred ďalšou prácou treba overiť aktuálny obsah a názvy súborov priamo v repozitári; inventár sa môže meniť. Tento dokument nie je náhradou zdrojových JSON dát.

## 11. História významných zmien

| Dátum | Zmena |
|---|---|
| 17. 12. 2026 | Audit dátových výstupov a pokrytia zdrojov. |
| 17. 12. 2026 | Odstránených 28 jednorazových diagnostických GitHub Actions workflow; 12 workflow ponechaných na ďalšiu kontrolu. |
| 17. 12. 2026 | Odstránený diagnostický JSON obsahujúci reťazec rozpoznaný ako Google API key z aktuálnej vetvy; historická Git verzia zostáva. |
| 17. 12. 2026 | Rozhodnutie nepoužívať Firecrawl ako hlavný produkčný crawler pre vysokú spotrebu kreditov a blokovanie hCaptcha. |
| 17. 12. 2026 | Vytvorený tento priebežný odovzdávací dokument. |
| 17. 12. 2026 | Doplnené pravidlo priebežnej aktualizácie projektového statusu a odložený plán na vytvorenie CONTRIBUTING.md pri začatí spolupráce alebo po stabilizácii postupov. |

## 12. Plán spolupráce a dokument CONTRIBUTING.md

**Stav: odložené – zatiaľ nevytvárať.**

Samostatný súbor `CONTRIBUTING.md` vytvoríme až vtedy, keď bude mať praktický význam pre zapojenie ďalších ľudí. Spúšťacím momentom bude aspoň jedna z týchto situácií:

- rozhodneme sa pozvať prvého externého spolupracovníka,
- ustáli sa spôsob denného monitorovania, archivácie a spracovania dokumentov,
- bude potrebné rozdeliť konkrétne úlohy medzi viacerých ľudí.

Vtedy dokument doplníme o:
- požiadavky na prístup a bezpečnosť (bez zdieľania tokenov a hesiel),
- štruktúru repozitára a význam dátových súborov,
- postup spustenia a testovania workflow,
- pravidlá pridávania zdrojov a spracovania PDF/OCR,
- pravidlá kontroly kvality, evidencie chýb a aktualizácie baseline,
- spôsob navrhovania zmien a ich kontroly.

Dovtedy zostáva `PROJECT_STATUS.md` hlavným odovzdávacím dokumentom. Pri dosiahnutí niektorého zo spúšťacích momentov treba vytvorenie `CONTRIBUTING.md` zaradiť medzi najbližšie úlohy.

## 13. Ako tento dokument udržiavať

Po každej významnej pracovnej etape aktualizovať:

1. dátum poslednej aktualizácie,
2. stav projektu jednou až dvoma vetami,
3. sekciu „Čo je už urobené“ – iba potvrdené výsledky,
4. pracovný plán – označiť dokončené úlohy a doplniť nové,
5. históriu významných zmien,
6. stav odložených úloh a ich spúšťacie podmienky.

Pri každom číselnom údaji uviesť dátum a zdrojový súbor. Ak je údaj len odhad, čiastočný alebo neoverený, výslovne to označiť. Nevymazávať staršie záznamy z histórie zmien; dopĺňať nové riadky.

---

**Pracovné pravidlo:** Tento súbor je živý projektový denník a odovzdávací dokument. README má zostať stručným vstupným opisom projektu; podrobný stav, rozhodnutia a ďalšie kroky patria sem.
