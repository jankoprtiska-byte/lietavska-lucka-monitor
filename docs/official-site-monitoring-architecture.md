# Architektúra monitorovania oficiálneho webu obce

**Rozhodnutie:** systém je monitor zmien a textový index, nie zrkadlo webu ani hromadný archív súborov.

## Ciele

- Zachytiť nové a zmenené oznamy, rozhodnutia a dokumenty.
- Uchovať názov, dátum, URL, stav zdroja a extrahovaný text v JSON.
- Umožniť fulltextové vyhľadávanie a porovnávanie historických znení.
- Minimalizovať úložisko a zbytočné sťahovanie.
- Neposúvať baseline po neúplnom behu.

## Čo sa ukladá

1. **Register a stav:** identifikátor, zdroj, URL, názov, dátumy prvého/posledného videnia, stav dostupnosti a kontrolné odtlačky.
2. **Textový záznam JSON:** extrahovaný text stránky alebo významnej prílohy, metadáta, metóda extrakcie a SHA-256 textu.
3. **Denný report JSON:** nové/zmenené/odstránené položky, stav každej kontrolovanej sekcie, chyby a úplnosť behu.

Originálne PDF/DOCX sa štandardne neukladajú. Uchová sa ich URL a získaný text. Originál sa uloží len pri výslovne určenej výnimke (napr. zásadné rozhodnutie, VZN alebo dokument, ktorého znenie je potrebné právne či historicky zachovať). Už existujúci kompletný archív zasadnutí OZ za rok 2026 sa nemení ani nemaže.

## Čo sa nesťahuje

- všetky prílohy len preto, že sa objavili v HTML,
- obrázky, ikony, CSS, JS, fonty a technické súbory,
- duplicitné odkazy a rovnaký obsah,
- rutinné alebo nerelevantné dokumenty mimo schváleného rozsahu.

## Filter pred extrakciou

1. Zdrojová sekcia musí byť v konfigurovanom zozname sledovaných sekcií.
2. Odkaz musí byť dokumentový odkaz alebo detail položky; nepreliezame automaticky všetky súbory hostiteľa.
3. Vyhodnotíme kategóriu a relevanciu. VZN, zastupiteľstvo, úradná tabuľa, rozpočet, územné plánovanie, investície a životné prostredie majú vysokú prioritu.
4. Najprv porovnáme stabilné ID/URL a metadáta; ak je dostupný ETag/Last-Modified, použijeme ich ako lacnú kontrolu.
5. Text sťahujeme/extrahujeme len pre nové alebo zmenené relevantné položky.
6. Rovnaký textový SHA-256 znamená rovnaký obsah, nie nový dokument.
7. Neisté prípady dostanú stav `review`; nič sa automaticky nemaže.

## JSON rozloženie

- `state/official_site_seen.json` – kompaktný register ID, URL, dátumov a hashov; bez plných textov.
- `data/official_site/items/<item_id>.json` – jeden samostatný JSON na jednu položku s textom a metadátami podľa [JSON Schema](../schemas/official_site_document.schema.json).
- `state/official_site_latest.json` – posledný súhrnný výsledok behu.
- `state/official_site_history.jsonl` – append-only udalosti zmien (nová/zmenená/odstránená položka, chyba zdroja).

Samostatné JSON súbory na položku znižujú konflikty a umožňujú meniť jeden záznam bez prepisovania veľkého spoločného súboru. Veľké texty sa nebudú kopírovať do denného reportu; report bude odkazovať na `item_id`.

## Pravidlá pre zmeny a výpadky

- Odstránenie položky z webu sa zaznamená ako `removed`; uložený textový záznam sa nemaže.
- Ak sa URL zmení, zachová sa starý odkaz aj nový odkaz a väzba medzi nimi, ak ju vieme spoľahlivo potvrdiť.
- Pri dočasnom výpadku sa položka neoznačí ako odstránená.
- Ak sekcia alebo významná časť zdroja zlyhá, beh je neúplný a baseline sa neposunie.
- Prvé úplné úspešné načítanie vytvorí tichý baseline: existujúce položky sa označia ako `baseline`, nie ako nové udalosti. Až ďalšie behy hlásia nové alebo zmenené položky.
- Diagnostický beh s `--max-sources` je vždy neúplný a nikdy nesmie aktualizovať baseline.
- Hash obsahu sa počíta z normalizovaného textu; hash originálnych bajtov sa eviduje iba vtedy, keď sa súbor aj tak stiahol na extrakciu.
- OCR sa nepúšťa plošne. Pri dôležitých dokumentoch a vybraných obrázkových prílohách sa najprv použije natívna textová extrakcia; Tesseract so slovenskými dátami slk+eng sa spustí až pri chýbajúcom alebo zjavne nekvalitnom texte. OCR sa vykonáva po stranách PDF, aby sa zachovali aj strany s natívnym textom.
- Spoločná implementácia je v ocr_fallback.py. Obecný monitor a eSMAO používajú Tesseract po neúspechu/nízkej kvalite PyMuPDF; archív zasadnutí OZ ponecháva RapidOCR ako prvú OCR voľbu a Tesseract ako nezávislý druhý stupeň.
- Na H96 sa Tesseract pripravuje do používateľského adresára bez zásahu do systémového Debianu cez scripts/bootstrap_tesseract.sh; cloudové workflowy inštalujú balíky tesseract-ocr a tesseract-ocr-slk.

## Výnimky – originálne súbory

Originál sa môže uchovať len ak:
- dokument má vysokú dôležitosť a je potrebné zachovať presné pôvodné znenie,
- obec zmenila alebo odstránila zásadný dokument,
- textová extrakcia nedokáže zachovať potrebný obsah/tabuľky/pečiatky,
- používateľ výslovne požiada o archiváciu.

Každá výnimka musí mať dôvod v metadátach. Automatická hromadná archivácia príloh je zakázaná.

## Porovnanie znení a interpretácia

- `change_diff.py` vytvára presné rozdiely medzi normalizovaným predchádzajúcim a aktuálnym textom. Záznam obsahuje pridané a odstránené riadky, unified diff, počty znakov a oba úplné texty.
- Pri webových stránkach sa predchádzajúci text číta zo samostatného JSON záznamu položky; kompaktný register hashov sám osebe na interpretáciu nestačí.
- Výstupy sa zhromažďujú v `state/change_analysis_pending.json`. Python neurčuje význam zmeny ani jej dopad na obyvateľov. Tieto úlohy patria ChatGPT, ktorý musí dostať celý kontext pred/po a odkaz na originál.
- Automatické API volanie ChatGPT zatiaľ nie je súčasťou workflowov; fronta je pripravený dátový vstup pre rannú úlohu.

## Prevádzkové metriky

Každý beh uvedie: počet kontrolovaných stránok, nových/zmenených položiek, extrahovaných textov, iba odkazov, duplicít, položiek na kontrolu, chýb a stav úplnosti. Počet odkazov na prílohy sa nesmie zamieňať s počtom stiahnutých alebo spracovaných dokumentov.

## Nasadenie

Najprv pilot na prioritných sekciách a niekoľkých typoch dokumentov. Až po kontrole falošných zmien, kvality extrakcie a objemu dát sa rozšíri na ďalšie sekcie. H96 používa len bežné povolené HTTP požiadavky; hCaptcha sa neobchádza.


## Implementácia pilotu (18. 12. 2026)

Prvá verzia je v repozitári:

- `official_site_monitor.py` – allow-list zberač stránok, odkazov a textov.
- `config/official_site_monitor.json` – 12 prioritných sekcií a limity zberu.
- `.github/workflows/official-site-json-monitor.yml` – pilot na self-hosted H96.

Pilot je bezpečne nastavený na dry-run: nevytvára ani nemení baseline. Pri úplnom a úspešnom zbere bude možné použiť `--apply`, ale až po kontrole výsledkov. Pri HTTP 429 zberač rešpektuje hlavičku `Retry-After` a okamžite zastaví ďalšie HTTP požiadavky v danom behu. Konfigurácia používa 3-sekundový odstup medzi požiadavkami.

Prvý pilotný beh `50392138729` dostal HTTP 429 na prvej stránke. Následný test `50392330856` potvrdil, že server vrátil `Retry-After: 600`; skript preto zastavil ďalšie požiadavky a všetky zostávajúce sekcie označil ako neskontrolované. Žiadny obsah sa neuložil a baseline sa neposunul. Toto je očakávané bezpečné správanie pri rate-limite.

PyMuPDF 1.26.7 sa úspešne nainštaloval a importoval v izolovanom `.venv` prostredí na H96; systémový Debian sa nemení. Offline test parsera a filtra prešiel v run `50392711278`. OCR zatiaľ nie je povolené. Nasledujúci živý diagnostický beh bude obmedzený na jedinú prioritnú stránku (`--max-sources 1`); takýto čiastočný beh nemôže vytvoriť baseline. Workflow zatiaľ nemá denný cron – automatické plánovanie sa pridá až po úspešnom pilote a overení, že prístup na obecný web je stabilný a primerane šetrný.

**Stav:** implementácia pilotu je uložená v GitHube; produkčný zber a baseline zatiaľ nie sú aktivované.


## Súvisiaci tematický katalóg ŽSK

ŽSK má vlastný RSS deduplikačný register `state/zsk_rss_seen.json`, ktorý zachováva všetky známe URL z kontrolovaných feedov. Vedľa neho sa vytvára menší tematický katalóg `state/zsk_rss_catalog.json`:

- položky s priamou väzbou na cementáreň alebo Lietavskú Lúčku majú klasifikáciu `relevant`,
- environmentálne/cementárske zhody bez potvrdenej lokálnej väzby majú klasifikáciu `review`,
- ostatné položky sa do tematického katalógu nekopírujú, ale ostávajú v deduplikačnom registri,
- katalóg obsahuje iba identifikátor, názov, URL, dátum, zdrojové feedy a dôvod klasifikácie; neukladá celé RSS texty.

Tým sa zachová ochrana pred opakovaným hlásením historických článkov bez toho, aby sa vytváral veľký archív nesúvisiacich správ.


## Záložná OCR vrstva (22. 12. 2026)

- Spoločná knižnica ocr_fallback.py poskytuje kontrolu kvality textu, Tesseract OCR pre obrázky a OCR po jednotlivých stranách PDF cez PyMuPDF renderovanie. Natívny text sa zachováva; OCR sa spúšťa iba na stranách s chýbajúcim alebo nekvalitným textom.
- Jazykový model: slk+eng. Metadáta rozlišujú natívnu extrakciu, Tesseract a čiastočný/neúspešný výsledok. Neúplný text sa nesmie označiť ako plne extrahovaný.
- official_site_monitor.py: záložný OCR pre prioritné PDF a vybrané obrázkové prílohy. H96 runner si Tesseract 5.5.0 a slovenské dáta rozbalí do používateľského adresára; systémový Debian sa nemení a nie je potrebné sudo.
- enrich_esmao_documents.py: rovnaká záložná vrstva pre nové PDF prílohy eSMAO na cloudovom runneri.
- council_2026_archive.py: RapidOCR zostáva prvou OCR metódou; Tesseract je nezávislá záloha pri chybe alebo nízkej kvalite RapidOCR.
- ŽSK RSS tok pracuje s HTML/RSS textom a v aktuálnom rozsahu nemá PDF ani obrázkovú OCR vetvu.
- Samostatný Google Apps Script a samostatný účet/repozitár prachvlucke nie sú súčasťou dostupného GitHub pripojenia; ich zdrojový kód nebol týmto nasadením zmenený.
