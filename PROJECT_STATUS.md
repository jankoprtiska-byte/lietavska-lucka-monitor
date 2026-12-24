# Stav a odovzdávacie informácie projektu

> **Účel dokumentu:** Toto je hlavný priebežne aktualizovaný prehľad projektu. Má umožniť pokračovať v práci aj po strate pôvodnej konverzácie a slúžiť ako vstupný dokument pre nových spolupracovníkov.
>
 > **Posledná aktualizácia:** 24. 12. 2026 (spoločné porovnávanie textov pred/po pre obec, ŽSK a eSMAO)  
> **Repozitár:** `jankoprtiska-byte/lietavska-lucka-monitor`  
> **Stav:** ŽSK RSS monitor má potvrdený úspešný beh. JSON-first monitor obecného webu má aktívny 55-položkový baseline a posledný overený beh skončil úspešne. eSMAO denný monitor po oprave synchronizácie výsledkov a doplnení podpory obrázkových príloh skončil úspešne (run `51076589056`). Archív zasadnutí OZ za rok 2026 je kompletný: 25/25 PDF a 162 strán textu. Spoločná záložná OCR vrstva Tesseract so slovenčinou je nasadená v obecnom a eSMAO monitoringu; archív OZ používa RapidOCR s Tesseract zálohou. Problematický skenovaný obecný PDF bol úspešne spracovaný priamo na H96. H96 používa self-hosted runner s labelmi `self-hosted, linux, ARM64, h96-home`.

---

## 1. Cieľ projektu

Vybudovať spoľahlivý systém na sledovanie nových informácií a dokumentov, ktoré sa týkajú obce Lietavská Lúčka, a relevantných informácií Žilinského samosprávneho kraja (ŽSK), najmä v súvislosti s plánovanou cementárňou v Lietavskej Lúčke.

Systém má:

1. pravidelne kontrolovať určené zdroje,
2. rozpoznávať nové alebo zmenené oznamy, úradné záznamy a dokumenty,
3. získavať text iba z nových alebo zmenených relevantných položiek,
4. ukladať text a metadáta do JSON spolu s odkazom na originál,
5. originálne PDF/DOCX štandardne nearchivovať; uchovať ich len pri zdôvodnenej výnimke,
6. uchovávať prehľad o úplnosti, chybách a nedostupných zdrojoch,
7. vytvárať prehľad zmien od posledného úspešného behu,
8. poskytovať štruktúrované výstupy pre samostatnú rannú úlohu ChatGPT.

Dôležitý princíp: **nájdený odkaz nie je to isté ako získaný text.** Originálny súbor sa štandardne neuchováva; evidujeme URL, stav získania textu, hash a prípadnú výnimku z pravidla.

## 2. Architektúra a hranice projektu

- Tento repozitár je dátovým, archívnym a monitorovacím projektom.
- Samotná ranná úloha „Ranný prehľad – Lietavská Lúčka“ beží v ChatGPT. Tento repozitár nie je jej backendom.
- Výstupy zo ŽSK RSS monitoringu sú už doplnené do existujúcej rannej úlohy ChatGPT. Prvé reálne ranné načítanie tejto integrácie ešte treba overiť. Výstupy eSMAO zatiaľ zostávajú v repozitári a ich integrácia do rannej úlohy nie je potvrdená.
- Repozitár je oddelený od `jankoprtiska-byte/ranna-uloha-data`. Nesmie meniť jeho súbory ani preberať jeho úlohy.
- Samostatný Google Apps Script vytvorený počas testovania slúžil len na experimenty so sťahovaním a OCR PDF. Nie je súčasťou produkčnej architektúry rannej úlohy.

## 3. Sledované zdroje

| Zdroj | Čo sledujeme | Poznámka |
|---|---|---|
| [eSMAO – Novinky](https://lietavskalucka.esmao.sk/cms/novinky/zoznam?CompanyOwnerID=1323) | Nové obecné príspevky | Dostupné alternatívnymi priamymi postupmi; historický archív bol mapovaný. |
| [eSMAO – Úradná tabuľa](https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam) | Zverejnené úradné dokumenty a prílohy | Získané záznamy a prílohy sú evidované v dátových výstupoch. |
| [Oficiálny web obce](https://lietavskalucka.sk/) | Oznamy, úradná tabuľa, zasadnutia OZ a ďalšie sekcie | Časť stránok blokuje hCaptcha; nemožno tvrdiť, že obsah webu je kompletne pokrytý. |
| [Žilinský samosprávny kraj](https://zilinskazupa.sk/) | Nové príspevky týkajúce sa cementárne Lietavská Lúčka a kvality ovzdušia v obci | Denný RSS monitor beží na domácom H96 Max X3 cez self-hosted GitHub Actions runner. Priama kontrola oficiálneho webu zostáva doplnkovou kontrolou, pretože RSS nepokrýva všetky dokumenty a sekcie. |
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

**Interpretácia a aktuálny stav:** eSMAO je zatiaľ najlepšie pokrytý a najpraktickejší zdroj. Denný prírastkový monitor už je nasadený a má potvrdený úspešný beh uvedený v sekcii 5.3. Výsledok jedného úspešného behu však ešte nedokazuje dlhodobú spoľahlivosť; treba sledovať ďalšie plánované behy.

**Trvalý eSMAO baseline vytvorený (17. 12. 2026):**

- Súbor `data/esmao_noticeboard_baseline_2026-12-17.json.gz.b64` bol uložený do repozitára. Obsahuje komprimovaný JSON s 197 jedinečnými položkami úradnej tabule: URL, názov, dátum zverejnenia a dátum aktualizácie.
- Súbor je gzip komprimovaný a následne Base64 kódovaný. Na načítanie v Pythone: `json.loads(gzip.decompress(base64.b64decode(Path(path).read_text())).decode("utf-8"))`.
- SHA-256 rozbaleného JSON: `d9060e06368e8f6c30ee7120ed738e0f950b256c87609d2351602249cafa5239`. Počet záznamov 197; všetky detailové URL sú jedinečné.
- Zdrojový audit obsahuje 219 odkazov na prílohy. Kompaktný baseline ich zámerne neobsahuje, pretože slúži na identifikáciu už známych položiek a zabránenie opakovanému hláseniu. Prílohy nových položiek bude denný monitor spracúvať až po objavení nového záznamu.
- Všetkých 9 aktuálnych aktualít je už pokrytých existujúcim historickým inventárom `data/esmao_news_archive_inventory_2026.json` (113 záznamov). Ten zostáva samostatným baseline pre aktuality.
- Pripravil som aj jednorazový importný skript `scripts/import_esmao_baseline.py` a workflow `.github/workflows/esmao-baseline-import.yml` na prípadnú obnovu plného baseline vrátane príloh z pôvodného Actions artefaktu. Tento workflow zatiaľ nemá potvrdený úspešný beh; kompaktný baseline bol uložený priamo do repozitára.

**Overenie reálneho behu a dostupných dát (17. 12. 2026):**

- GitHub Actions run `50020015080` skončil úspešne; artifact `municipality-full-document-audit` (ID `17101411191`) obsahuje kompletné výstupy zberu, sťahovania príloh a OCR. Artifact je dočasný a jeho uvedená expirácia je 31. 12. 2026.
- V skutočnom výstupe `municipality_discovery.json` je stav `complete: true`: 9 aktualít, 197 položiek úradnej tabule a 0 položiek v eSMAO zozname zasadnutí. Zber prešiel 1 stránku aktualít a 15 strán úradnej tabule bez evidovaných chýb.
- `municipality_documents.json`: 227/227 príloh stiahnutých, 0 zlyhaní; 226 PDF.
- `municipality_ocr.json`: 41/41 cieľov spracovaných, 99/99 strán s textom, 0 chýb, 0 dokumentov na manuálnu kontrolu.
- Všetkých 9 aktuálnych aktualít sa nachádza aj v historickom inventári 113 noviniek za rok 2026. Historický inventár preto môže pokryť počiatočný baseline aktualít za rok 2026; pre úradnú tabuľu treba pripraviť trvalý kompaktný baseline z 197 položiek.
- Plný auditný artifact je dočasný a podľa vtedajšej evidencie mal expirovať 31. 12. 2026. Trvalý kompaktný baseline úradnej tabule je však uložený v repozitári a denný monitor ukladá svoj stav do `data/monitor/known.json`, `latest.json` a `history.json`. Samotné plné texty všetkých 227 príloh/OCR výstupov nie sú týmto baseline automaticky archivované.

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

**Stav: archív 2026 kompletne spracovaný.**

- Oficiálny archív obsahuje 8 zasadnutí: 9. 2., 13. 4., 27. 4., 29. 6., 7. 9., 12. 10., 17. 11. a 14. 12. 2026.
- Zmapovaných a stiahnutých je všetkých 25 publikovaných PDF položiek. Sťahovanie prebehlo z domácej siete cez H96 Max X3; pri všetkých 25 položkách boli overené HTTP 200 a PDF podpis. H96 dokázal otvoriť oficiálne stránky aj súbory bez hCaptcha.
- Originálne PDF sú trvalo uložené v data/council_2026_pdfs_2026.zip (7 247 452 bajtov). Súčet pôvodných PDF je 7 706 435 bajtov. SHA-256 ZIP archívu: 45b1a3cc35fb7a15faacc0cde22e210e23deb0bba468b749089b99bc46fdbaa6.
- Trvalý textový archív data/council_2026_text.json obsahuje 25/25 dokumentov s úplným textom: 162/162 strán, 286 226 znakov, 0 chýb a 0 čiastočných dokumentov. Všetky strany mali vložený text; OCR fallback nebol potrebný.
- data/council_2026_seed.json má complete: true, pdf_binary_archive_complete: true a content_archive_complete: true. Obsahuje zdrojové URL, dátumy, názvy, názvy súborov, SHA-256 a väzby na archivované PDF.
- Zasadnutie 14. 12. 2026 má na oficiálnej stránke zverejnenú pozvánku, uznesenia a dochádzku; samostatná zápisnica na tejto stránke uvedená nie je. Preto je správny počet pre toto zasadnutie 3 dokumenty, nie chýbajúci štvrtý dokument.
- Úspešný kompletný beh: GitHub Actions run 50388010961; H96 sťahovanie aj cloudová extrakcia skončili úspešne.

**Zostávajúca samostatná úloha:** vytvoriť denný prírastkový monitoring budúcich zasadnutí a jeho baseline. To nie je prekážka úplnosti historického archívu za rok 2026.

### 4.4 Zmluvy, faktúry a objednávky

Doterajšie diagnostické inventáre uvádzajú:

- Zmluvy: oficiálny index približne 1 177 záznamov. Priamy automatizovaný prístup bol obmedzený hCaptcha. Alternatívny CRZ mirror obsahoval 408 záznamov za obdobie 2024 až 8. 12. 2026; otvorený CRZ export je širší dataset, nie však náhrada všetkých obecných registrov.
- Faktúry: index približne 5 975 záznamov, posledný viditeľný dátum 27. 11. 2026, približne 239 strán.
- Objednávky: index približne 2 006 záznamov, posledný viditeľný dátum 27. 11. 2026.
- Pri faktúrach a objednávkach nebola úplnosť priameho automatizovaného sťahovania potvrdená; viaceré prístupy narážali na hCaptcha. eSMAO objednávkový zdroj neposkytol použiteľný úplný feed.

**Interpretácia:** ide o inventárne počty a čiastočné alternatívne zdroje, nie o potvrdený kompletný archív všetkých zmlúv, faktúr a objednávok.

## 5. GitHub Actions – aktuálny stav

Pri kontrole 18. 12. 2026 je v `.github/workflows/` **18 workflow súborov**. Aktuálny inventár z GitHubu:

- `council-2026-archive.yml`
- `council-2026-map.yml`
- `council-document-audit.yml`
- `council-h96-access-probe.yml`
- `council-wayback-availability.yml`
- `esmao-baseline-import.yml`
- `esmao-daily-monitor.yml`
- `esmao-news-archive-audit.yml`
- `municipality-discovery.yml`
- `portal-test.yml`
- `pravenec-forms-mirror-audit.yml`
- `tuzina-forms-mirror-audit.yml`
- `wayback-auxiliary-documents-probe.yml`
- `wayback-auxiliary-format-probe.yml`
- `wayback-document-extract.yml`
- `zsk-access-probe.yml`
- `zsk-rss-analysis.yml`
- `zsk-rss-monitor.yml`

Zoznam je aktuálny inventár názvov, nie tvrdenie, že všetkých 18 workflow je produkčných alebo pravidelne spúšťaných. Z nich sú denné monitory eSMAO a ŽSK; ostatné slúžia najmä na archívne, jednorazové alebo diagnostické účely.

Historický audit z 17. 12. 2026 odstránil 28 jednorazových diagnostických workflow a podrobne skontroloval vtedajších 12 zostávajúcich workflow. V tom čase žiadny z týchto 12 nemal denný schedule; toto historické zistenie sa nevzťahuje na neskôr pridané workflow.

### 5.1 Výsledok historického auditu pôvodných 12 workflow

| Workflow | Skutočný účel a zistenie | Odporúčané naloženie |
|---|---|---|
| council-2026-archive.yml | Dvojstupňový archivačný workflow: H96 sťahuje oficiálne PDF a ukladá ich do trvalého ZIP archívu; cloudový runner extrahuje text. Úspešný beh 18. 12. 2026: 25/25 PDF, 162 strán, 0 chýb. | Ponechať ako archivačný nástroj; nie je to denný monitor. |
| council-2026-map.yml | Mapuje pevne zadaných 8 zasadnutí v roku 2026; archív je už trvalo uložený a spracovaný. | Ponechať iba ako diagnostický nástroj alebo neskôr odstrániť po zachovaní výsledkov. |
| council-document-audit.yml | Diagnosticky testuje priame stiahnutie a text PDF; hlavný archív už je dokončený. | Diagnostická/QA úloha; možno ponechať na opakované testy dostupnosti. |
| council-h96-access-probe.yml | Manuálne overuje dostupnosť oficiálnych stránok a PDF z domáceho H96 bez interakcie s CAPTCHA. | Diagnostický nástroj; manuálne spúšťanie podľa potreby. |
| council-wayback-availability.yml | Overuje historické snímky 25 PDF cez Wayback a dopĺňa archívny manifest. | Jednorazová archívna úloha; ponechať výsledky, nespúšťať denne. |
| esmao-news-archive-audit.yml | Rekonštruuje historický archív eSMAO za rok 2026; inventár obsahuje 113 záznamov z 16 dátumových dotazov. | Zachovať historický inventár; skript nie je denný prírastkový monitor. |
| municipality-discovery.yml | Najpoužiteľnejší základ pre obec: prechádza eSMAO aktuality, úradnú tabuľu a zasadnutia, následne sťahuje prílohy a spúšťa OCR. Nejde o crawler oficiálneho webu lietavskalucka.sk. Výstupy sú v artifacts s retenciou 14 dní, nie v trvalom dátovom registri. | Znovu použiť časť logiky, ale rozdeliť na ľahký denný zber metadát a spracovanie iba nových príloh. |
| portal-test.yml | Diagnostikuje dostupnosť a odkazy na eSMAO novinkách, úradnej tabuli a hlavnej stránke ŽSK. Nevyhľadáva obsah o cementárni. Výstupy sú iba artifacts. | Ponechať dočasne na testovanie prístupu; nenazývať ho monitorom ŽSK. |
| pravenec-forms-mirror-audit.yml | Porovnáva formuláre obce s verejným zrkadlom v Pravenci; 20 súborov nájdených, 19 s textom. Výstup sa zapisuje do dát. | Vedľajší výskumný nástroj; mimo jadra denného monitoringu. |
| tuzina-forms-mirror-audit.yml | Skúma zrkadlový zdroj v Tužine, ale posledný výstup uvádza 0 odkazov a 0 súborov. | Bez preukázaného praktického prínosu; kandidát na odstránenie po archivovaní výsledku. |
| wayback-auxiliary-documents-probe.yml | Kontroluje dostupnosť historických snímok pomocných dokumentov; výsledok je artifact, nie trvalý register. | Jednorazová archívna diagnostika. |
| wayback-auxiliary-format-probe.yml | Testuje získanie a extrakciu 14 vzoriek rôznych formátov; 13 bolo stiahnutých a textovo spracovaných. | Zachovať výsledný report a poznatky o formátoch; samotný test už nie je dennou úlohou. |
| wayback-document-extract.yml | Má pevne zadaných 8 historických dokumentov; vytvára textové súbory a manifest v data/wayback_extractions/. | Jednorazová archívna úloha; výstupy sú trvalé v repozitári. |

### 5.2 Spoločné technické zistenia

- Pôvodný audit 17. 12. 2026 zistil, že vtedajších 12 workflow nemalo schedule. Následne bol pridaný `esmao-daily-monitor.yml` a jeho denný schedule je už aktívny (cron `30 3 * * *`, 03:30 UTC).
- `esmao-daily-monitor.yml` je samostatný denný monitor eSMAO; používa cloudový runner `ubuntu-24.04`, nie H96. YAML má aktívny `schedule` cron `30 3 * * *` UTC aj `workflow_dispatch`, hoci komentár nad schedule stále nesprávne tvrdí, že ho treba ešte odkomentovať.
- `municipality-discovery.yml` zostáva archivačným nástrojom pre obec; denný monitor je oddelený a kontroluje eSMAO aktuality a úradnú tabuľu.
- `portal-test.yml` a `zsk-access-probe.yml` sú diagnostické nástroje. Tematické denné sledovanie ŽSK vykonáva samostatný `zsk-rss-monitor.yml`; širšiu jednorazovú analýzu RSS vykonáva `zsk-rss-analysis.yml`.
- Viaceré workflow ukladajú výsledky len ako dočasné GitHub Actions artifacts (retencia 14 alebo 30 dní). Takéto výstupy nie sú trvalým dátovým registrom.
- Historické/archívne workflow sa nesmú zamieňať s denným monitoringom. OCR a sťahovanie všetkých príloh pri každom dennom behu by bolo zbytočne nákladné a pomalé.
- Denné workflow zapisujú svoje stavové/reportovacie súbory do vetvy `main`. eSMAO monitor posúva register známych položiek iba pri kompletnom behu; rovnakú zásadu treba zachovať aj pri budúcich úpravách. Spôsob súbežného zápisu viacerých workflow treba sledovať, aby sa nestratili commity alebo neprepisovali stavové súbory.

**Záver auditu z 17. 12. 2026:** Obsahový audit vtedajších 12 workflow je dokončený. Následne boli nasadené samostatné denné monitory eSMAO a ŽSK s trvalými stavovými/reportovacími súbormi. Starší auditný zoznam a jeho odporúčania sú historickým záznamom; aktuálny stav je uvedený v sekciách 5.2, 5.3 a 6.1.


### 5.3 Denný monitor eSMAO – aktuálny stav (18. 12. 2026)

- Workflow: `.github/workflows/esmao-daily-monitor.yml`; skript: `monitor_esmao.py`.
- Workflow obsahuje `workflow_dispatch` aj aktívny plánovač `schedule` s cron výrazom `30 3 * * *` (03:30 UTC). Beží zatiaľ na cloudovom runneri `ubuntu-24.04`, nie na domácom H96.
- GitHub Actions run **50271308954**: event `schedule`, stav `completed`, výsledok `success`; spustený 18. 12. 2026 o 09:58:21 UTC.
- Výstup `data/monitor/latest.json` z 18. 12. 2026 09:59:14 UTC: `complete: true`, 9 aktualít, 197 položiek úradnej tabule, 0 nových položiek, 0 chýb.
- `data/monitor/known.json` je trvalý register známych identifikátorov; `history.json` je zatiaľ prázdny, pretože neboli nájdené nové položky.
- Dôležité: komentár vo workflow stále hovorí, že denný schedule treba odkomentovať až po testoch, ale schedule je v YAML už aktívny. Dokumentácia preto odteraz eviduje skutočný stav, nie komentár.
- Čas v cron konfigurácii (03:30 UTC) sa nezhoduje s časom potvrdeného behu (09:58 UTC). Presný čas vykonania treba ďalej sledovať; nesľubovať používateľovi presný čas doručenia.
- Aktuálny beh je úspešný kontrolný bod, nie dôkaz dlhodobej spoľahlivosti. Monitor treba ďalej sledovať počas viacerých dní.
- **Opravené 18. 12. 2026:** `monitor_esmao.py` teraz načítava skutočný súbor `data/esmao_noticeboard_baseline_2026-12-17.json.gz.b64` cez Base64 + gzip a následne validuje JSON štruktúru aj URL položiek. Režim `--check-baselines` overuje oba baseline súbory bez spustenia monitoringu a bez zmeny `known.json`. Workflow vykoná túto kontrolu pred inštaláciou Playwrightu. Samotné vykonanie validačného kroku v GitHub Actions treba potvrdiť pri najbližšom behu.
- **Otvorená dokumentačná nepresnosť:** komentár vo workflow hovorí, že schedule treba ešte odkomentovať, hoci schedule je aktívny. Treba opraviť komentár, nie schedule.

## 6.1 ŽSK – sieťová diagnostika, domáci runner a denný RSS monitoring (18. 12. 2026)

### Výsledky sieťovej diagnostiky
- GitHub Actions (cloud/Azure): `ConnectTimeout` po 20 sekundách.
- Google Apps Script (GCP): timeout približne po 50 sekundách.
- Cloudflare Worker: HTTP 522.
- Domáce pripojenie cez slovenskú IP: RSS `/feed/`, `/robots.txt` a `/wp-sitemap.xml` boli dostupné.
- WordPress REST API endpoint `/wp-json/wp/v2/posts` vracia `404 rest_no_route`.
Tri cloudové prostredia zlyhali pri priamom prístupe, zatiaľ čo domáce pripojenie fungovalo. To naznačuje obmedzenie podľa pôvodu/siete alebo ochrannú politiku servera; samo osebe to nedokazuje úmyselnú geoblokáciu.

### H96 Max X3 – skutočný stav zariadenia
- Model: **H96 Max X3**, Amlogic S905X3, 4 GB RAM / 64 GB eMMC.
- Operačný systém: **Debian GNU/Linux 13 (Trixie), nie Armbian**.
- Kernel: `6.18.64-meson64`; architektúra `aarch64` / `arm64`.
- Debian beží z USB disku: `/dev/sda2` (ext4) ako root a `/dev/sda1` (vfat) ako `/boot`.
- Interné eMMC zostalo nedotknuté; neprebiehal zápis do eMMC ani zmena bootloadera.
- Ethernet a SSH server OpenSSH sú funkčné; SSH bolo overené z Windows na rezervovanej adrese `192.168.18.36`.
- Používateľ `github-runner` je neprivilegovaný a nie je členom skupiny sudo.

### Self-hosted GitHub Actions runner – nainštalovaný a funkčný
- Runner **v2.339.1**, linux ARM64, umiestnený v `/opt/actions-runner`, beží pod používateľom `github-runner`.
- Názov v repozitári: `h96-max-x3`; labely: `self-hosted`, `linux`, `ARM64`, `h96-home`.
- Systemd služba `actions.runner.jankoprtiska-byte-lietavska-lucka-monitor.h96-max-x3.service` je povolená pri štarte a bola overená ako aktívna.
- Runner sa v GitHub Settings → Actions → Runners zobrazil ako **Idle** (online a pripravený na úlohy).
- SHA-256 archívu runnera bol overený voči oficiálnemu digestu GitHub release.
- Testovací workflow ZSK Access Probe úspešne bežal na H96; run **50378218176** potvrdil reálne vykonanie jobu na domácom zariadení.
- Runner nemá sudo oprávnenia. Token registrácie sa neukladá do repozitára.

### ZSK RSS analýza – dokončená
- Analyzátor `zsk_rss_analyze.py`; workflow `.github/workflows/zsk-rss-analysis.yml`.
- Úspešný beh **50381810395**; report `diagnostics/ZSK_RSS_ANALYSIS_2026-12-18.md`.
- Otestovaných 16 URL variantov; 14 feedov úspešných a 2 koncové HTTP 404 správne rozpoznané ako koniec stránkovania.
- Získaných 63 unikátnych položiek.
- Jediný nájdený článok výslovne spomínajúci prevádzku cementárne v Lietavskej Lúčke bol publikovaný 14. 12. 2026. ŽSK uvádza komunikáciu so štátnymi orgánmi a samosprávami, zhromažďovanie výsledkov meraní a kontrol a čakanie na vyhodnotenie monitorovania kvality ovzdušia SHMÚ. Článok neuvádza namerané hodnoty, prekročenia limitov, závery kontrol ani termín zverejnenia výsledkov.

### Denný RSS monitoring ŽSK – nasadený
- Skript `zsk_rss_monitor.py`; workflow `.github/workflows/zsk-rss-monitor.yml`.
- Denný cron `30 3 * * *` UTC (04:30 SEČ / 05:30 SELČ), runner labely `self-hosted, linux, ARM64, h96-home`.
- Kontroluje 10 RSS URL vrátane vyhľadávania Lietavskej Lúčky, cementu, cementární, súvisiacich fráz a hlavných aktualít.
- Deduplikuje články podľa stabilného identifikátora/URL a porovnáva ich s `state/zsk_rss_seen.json`.
- Ukladá `state/zsk_rss_latest.json` a `state/zsk_rss_latest.md`; vytvára artifact s retenciou 30 dní.
- Prvý úspešný beh **50382645654** vytvoril baseline 63 unikátnych článkov; staršie články správne neoznačil za nové.
- Workflow zapisuje stav a report do repozitára pomocou `GITHUB_TOKEN`. Push trigger je obmedzený tak, aby stavové súbory nespúšťali nekonečnú slučku.

### Integrácia do rannej úlohy ChatGPT
- Existujúca aktívna automatizácia „Ranný prehľad Lietavská Lúčka“ má doplnené načítanie `state/zsk_rss_latest.json` z GitHubu.
- Pri načítaní sa má overiť `status == "ok"`, nulový počet zlyhaných feedov a čerstvosť reportu (najviac 30 hodín, bez budúceho timestampu).
- Pri platnom reporte sa spracujú nové relevantné články a deduplikujú podľa URL.
- Pri neplatnom alebo zastaranom reporte sa nesmie vyhlásiť, že sa nenašli nové informácie; má pokračovať priama kontrola oficiálneho webu a uviesť konkrétne zlyhanie RSS reportu.
- Priama kontrola oficiálnych sekcií ŽSK zostáva zachovaná, pretože RSS nepokrýva všetky PDF, uznesenia a zápisnice.
- Prvý ranný beh, ktorý túto integráciu reálne použije, ešte treba skontrolovať.

### Bezpečnostné a prevádzkové zásady H96
- Debian beží z USB; interné eMMC a bootloader sa nemenia.
- Nespúšťať `aml-multiboot-setup.sh` ani iné zásahy do bootloadera bez samostatného zdôvodnenia a výslovného súhlasu používateľa.
- Nevykonávať flashovanie Android firmvéru ani formátovanie interného úložiska.
- Runner ponechať ako neprivilegovaného používateľa; nepridávať mu sudo ani docker group bez konkrétnej potreby.
- Udržiavať systémové aktualizácie a kontrolovať stav služby runnera. Pri chybe workflow rozlišovať chybu domácej siete, služby runnera a samotného RSS zdroja.

## 6. Firecrawl – rozhodnutie

Firecrawl sa nemá používať ako hlavný produkčný crawler tohto projektu.

Dôvod: pri poslednom crawle sitemap sa z 100 stránok podarilo získať obsah len z 25; 75 stránok bolo blokovaných hCaptcha. Spotreba kreditov preto nebola primeraná získanému výsledku.

Dňa 17. 12. 2026 ďalší pokus o jednorazové načítanie domovskej stránky ŽSK cez pripojený Firecrawl neprebehol, pretože dostupný kreditový limit bol vyčerpaný. Nespúšťať opakované pokusy s inými parametrami; denný monitoring navrhnúť bez závislosti od Firecrawl.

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
- [x] Dokončiť spracovanie 25 namapovaných PDF zo zasadnutí OZ za rok 2026: 25/25 stiahnutých, 162/162 strán s úplným textom, 0 chýb.
- [x] Overiť úplnosť strán a kvalitu textu; všetkých 162 strán má vložený text, OCR nebolo potrebné a neboli zistené nečitateľné strany.
- [x] Rozlíšiť trvalé súbory v repozitári od dočasných GitHub Actions artifacts; originálne PDF aj textový archív sú trvalé súbory v repozitári.
- [ ] Vytvoriť baseline až po kontrole úplnosti a uložiť jeho dátum a rozsah.

### Priorita 2 – denné sledovanie zdrojov

- [x] Nasadiť denný prírastkový monitoring eSMAO noviniek a úradnej tabule; potvrdený úspešný beh 18. 12. 2026.
- [ ] Dokončiť monitoring dostupných sekcií oficiálneho webu obce.
- [x] Nasadiť denný RSS monitoring ŽSK na domácom H96 a uložiť trvalý baseline/report.
- [x] Integrovať načítanie výsledkov RSS monitoringu do existujúcej rannej úlohy ChatGPT; prvý reálny ranný beh integrácie ešte overiť.
- [ ] Pokračovať v priamej kontrole oficiálneho webu ŽSK, pretože RSS nepokrýva všetky dokumenty a sekcie.
- [x] Aktivovať plánované spúšťanie eSMAO monitora; naďalej sledovať úspešnosť a čas reálneho spúšťania.
- [x] Pripraviť Debian 13 na H96 Max X3 z USB, nainštalovať a overiť self-hosted GitHub Actions runner.
- [x] Pri eSMAO monitore implementovať pravidlo, že pri neúplnom behu sa register známych položiek neposúva.
- [x] V eSMAO aj ŽSK reportoch zaznamenávať čas kontroly, kontrolované zdroje, nové položky, chyby a stav úplnosti.
- [ ] Opraviť nesúlad názvu/kompresie eSMAO baseline súboru v `monitor_esmao.py` a bezpečne otestovať obnovu registra.

### Priorita 3 – výstup pre ranný prehľad

- [x] Vytvoriť strojovo čitateľné JSON reporty pre eSMAO (`data/monitor/latest.json`) a ŽSK (`state/zsk_rss_latest.json`).
- [x] Pri položkách monitoringu uvádzať zdrojové URL; ŽSK report obsahuje aj stav jednotlivých feedov a chyby.
- [x] Oddeliť nové položky od už známych položiek v oboch monitoroch.
- [x] Uvádzať stav pokrytia a prípadné výpadky zdrojov.
- [x] Doplniť načítanie ŽSK reportu do existujúcej rannej úlohy ChatGPT.
- [ ] Overiť prvý reálny ranný beh integrácie ŽSK.
- [ ] Rozhodnúť, či a ako sa má do rannej úlohy integrovať aj eSMAO JSON report.

### Priorita 4 – upratať zostávajúce workflow

- [x] Skontrolovať všetkých 12 zostávajúcich workflow a súvisiace hlavné skripty (17. 12. 2026).
- [x] Roztriediť ich na znovupoužiteľné časti, archivačné úlohy a diagnostické experimenty.
- [x] Prejsť historické archívne/diagnostické workflowy a odstrániť tie, ktoré už nemajú prevádzkový účel; užitočné výstupy zostali zachované.
- [x] Zjednodušiť README a doplniť `docs/repository-operations.md` s inventárom aktívnych workflowov, závislosťami a pravidlami údržby.
- [ ] Zjednotiť spôsob ukladania výstupov a ochranu pred súbežnými zápismi do `main`.

## 9. Nová architektúra: JSON textový index namiesto hromadného archívu

Rozhodnutie z 18. 12. 2026: oficiálny web sa bude monitorovať ako zdroj informácií a zmien, nie zrkadliť ako súborový archív. Texty relevantných dokumentov sa budú uchovávať v JSON; originálne PDF/DOCX zostanú na serveri obce a v našich záznamoch bude ich priamy odkaz.

- `state/official_site_seen.json` – kompaktný register položiek, URL a hashov.
- `data/official_site/items/<item_id>.json` – text a metadáta jednej relevantnej položky.
- `state/official_site_latest.json` – posledný report behu.
- `state/official_site_history.jsonl` – append-only história udalostí.
- Schéma záznamu: `schemas/official_site_document.schema.json`.
- Podrobný návrh: `docs/official-site-monitoring-architecture.md`.

**Bez plošného sťahovania príloh.** Systém najprv filtruje sekciu, typ a relevanciu. Text získa len pre nové alebo zmenené relevantné položky. Duplicity rozpozná podľa stabilného ID/URL a SHA-256 normalizovaného textu. OCR sa použije len pre dôležité skenované dokumenty. Originál sa uloží iba pri zdôvodnenej výnimke; už existujúci archív zasadnutí OZ za rok 2026 zostáva nedotknutý.

### Výsledok rozšíreného auditu H96 (18. 12. 2026)

- Run [50389744687](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50389744687) skončil úspešne ako diagnostický job.
- Live sitemap poskytla 94 URL; 85 stránok vrátilo HTML, 9 malo iný výsledok, hCaptcha sa nezistila.
- Z HTML sa nazbieralo 731 jedinečných odkazov na súbory. Kontrola všetkých 731 skončila ako sieťová chyba; neznamená to, že súbory neexistujú alebo že sú všetky nedostupné. Ide o príliš široký inventár vrátane generovaných download URL a treba ho nahradiť cieleným testom prioritných položiek.
- Artifact sa pre chybný viacriadkový zápis cesty v tomto konkrétnom behu nenahral. Údaje vyššie sú potvrdené z job logu.
- Záver: HTML inventár je užitočný, ale počet odkazov nesmie viesť k plošnému sťahovaniu ani archivácii.

## 10. Pravidlá pre vytváranie baseline a vyhodnocovanie zmien

1. Baseline vytvoriť až po úspešnom a dostatočne úplnom prvom zbere.
2. Pri neúplnom behu baseline neposúvať.
3. Nové záznamy porovnávať podľa stabilného identifikátora; ak neexistuje, použiť kombináciu zdroja, URL, názvu a dátumu.
4. Zmenu názvu alebo metadát nevyhodnotiť automaticky ako nový dokument, kým sa neoverí obsah.
5. Každú nedostupnú stránku, prílohu alebo chybu OCR evidovať samostatne.
6. V reporte jasne odlišovať „nenašlo sa nič nové“ od „zdroj sa nepodarilo skontrolovať“.

## 11. Dôležité dátové výstupy

V priečinkoch `data/`, `state/` a `diagnostics/` sa nachádzajú JSON inventáre, výsledky denných monitorov, diagnostické reporty, OCR výstupy a ďalšie pracovné dáta. Medzi dôležité výstupy patria:

- `coverage_status_2026-12-17.json` – súhrn pokrytia zdrojov a stavu spracovania.
- `official_site_page_inventory_2026-12-17.json` – inventár stránok oficiálneho webu.
- `council_2026_seed.json` – kompletný manifest 8 zasadnutí a 25 PDF vrátane metadát a kontrolných súčtov.
- `council_2026_pdfs_2026.zip` – trvalý archív všetkých 25 originálnych PDF.
- `council_2026_text.json` – kompletný textový archív 25 dokumentov / 162 strán / 286 226 znakov.
- `wayback_extractions/` – textové výstupy získané z historických snímok.
- `data/monitor/latest.json` – posledný výsledok denného eSMAO monitoringu.
- `data/monitor/known.json` – trvalý register už známych eSMAO položiek.
- `data/monitor/history.json` – história nových eSMAO položiek.
- `state/zsk_rss_latest.json` a `state/zsk_rss_latest.md` – posledný strojový a čitateľný report ŽSK.
- `state/zsk_rss_seen.json` – trvalý register už spracovaných RSS položiek ŽSK.

Pred ďalšou prácou treba overiť aktuálny obsah a názvy súborov priamo v repozitári; inventár sa môže meniť. Tento dokument nie je náhradou zdrojových JSON dát.

## 12. História významných zmien

| Dátum | Zmena |
|---|---|
| 17. 12. 2026 | Audit dátových výstupov a pokrytia zdrojov. |
| 17. 12. 2026 | Odstránených 28 jednorazových diagnostických GitHub Actions workflow; 12 workflow ponechaných na ďalšiu kontrolu. |
| 17. 12. 2026 | Odstránený diagnostický JSON obsahujúci reťazec rozpoznaný ako Google API key z aktuálnej vetvy; historická Git verzia zostáva. |
| 17. 12. 2026 | Rozhodnutie nepoužívať Firecrawl ako hlavný produkčný crawler pre vysokú spotrebu kreditov a blokovanie hCaptcha. |
| 17. 12. 2026 | Vytvorený tento priebežný odovzdávací dokument. |
| 17. 12. 2026 | Dokončený obsahový audit všetkých 12 zostávajúcich GitHub Actions workflow a hlavných skriptov; potvrdené, že žiadny nemá denný schedule. Nič nebolo odstránené. |
| 17. 12. 2026 | Otvorený a skontrolovaný plný artifact úspešného eSMAO behu: 9 aktualít, 197 položiek úradnej tabule, 227 stiahnutých príloh a 41 úspešných OCR/extrakčných cieľov; artifact expirovaný 31. 12. 2026. |
| 17. 12. 2026 | Vytvorený a uložený trvalý kompaktný baseline 197 položiek eSMAO úradnej tabule; 9 aktualít už pokrýva existujúci 113-položkový historický inventár. |
| 17. 12. 2026 | Spresnený pôvodný stav archívu zasadnutí OZ: cloudový priamy beh zlyhal na hCaptcha; vtedy bolo textovo overených 8/25 PDF. |
| 17. 12. 2026 | Doplnené pravidlo priebežnej aktualizácie projektového statusu a odložený plán na vytvorenie CONTRIBUTING.md pri začatí spolupráce alebo po stabilizácii postupov. |
| 17. 12. 2026 | Diagnostika ŽSK: podľa dodaných výsledkov zlyhali priame požiadavky z GitHub Actions, Google Apps Script a Cloudflare Worker; RSS, robots.txt a sitemap fungovali z domácej slovenskej IP. |
| 17. 12. 2026 | Používateľ rozhodol o variante B – domáci self-hosted GitHub Actions runner na H96 Max X3. Pôvodný plánovací záznam nesprávne uvádzal Armbian; skutočne nainštalovaný a používaný systém je Debian 13 Trixie z USB. |
| 18. 12. 2026 | Potvrdený plánovaný úspešný beh eSMAO monitora (run 50271308954): 9 aktualít, 197 položiek úradnej tabule, 0 nových položiek a 0 chýb. |
| 18. 12. 2026 | Dokončená konfigurácia H96 Max X3: Debian 13 Trixie z USB, neprivilegovaný používateľ github-runner a aktívna systemd služba GitHub Actions runner v2.339.1. Overený úspešný testovací job na H96. |
| 18. 12. 2026 | Dokončená RSS analýza ŽSK: 16 URL variantov, 14 úspešných feedov, 63 unikátnych článkov a report diagnostics/ZSK_RSS_ANALYSIS_2026-12-18.md. |
| 18. 12. 2026 | Nasadený denný RSS monitor ŽSK na H96; prvý beh vytvoril baseline 63 článkov a uložil stav/report do state/. |
| 18. 12. 2026 | Doplnená integrácia výsledkov RSS monitoringu ŽSK do existujúcej rannej úlohy ChatGPT; prvé reálne načítanie v rannom behu ešte treba overiť. |
| 18. 12. 2026 | Opätovne skontrolovaný aktuálny stav repozitára: 18 workflow súborov, denný eSMAO monitor na cloudovom runneri a denný ŽSK RSS monitor na H96. Opravené zastarané tvrdenia v projektovom statuse a zdokumentovaný nesúlad cesty k eSMAO baseline. |
| 18. 12. 2026 | Dokončený archív zasadnutí OZ za rok 2026: H96 bez hCaptcha stiahol a overil 25/25 PDF, trvalý ZIP má 7 247 452 bajtov; cloudová extrakcia spracovala 25/25 dokumentov, 162/162 strán a 286 226 znakov bez chyby. Úspešný workflow run 50388010961. |
| 18. 12. 2026 | Pri kontrole eSMAO monitora zistený nesúlad medzi komentárom workflow a aktívnym schedule a fallback cesta k baseline, ktorá nezodpovedá uloženému názvu gzip+base64 súboru. |

## 13. Plán spolupráce a dokument CONTRIBUTING.md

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

## 14. Ako tento dokument udržiavať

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

| 18. 12. 2026 | Zmenená koncepcia monitorovania obecného webu: namiesto hromadnej archivácie originálnych príloh sa bude uchovávať odkaz a relevantný extrahovaný text v JSON; pridaná dokumentácia architektúry a JSON Schema. |
| 18. 12. 2026 | Opravené načítanie komprimovaného eSMAO baseline (Base64 + gzip), pridaný bezpečný režim `--check-baselines` a validačný krok na začiatok denného workflow; odstránený aj zastaraný komentár o aktivácii schedule. |

### 4.5 Priamy prístup na oficiálny web cez domáci H96 – potvrdené 18. 12. 2026

Dôležitý nový výsledok: oficiálny web, ktorý bol z cloudových runnerov a externých crawlerov často blokovaný hCaptcha, je z domáceho H96 Max X3 dostupný obyčajnými HTTP GET požiadavkami. Nešlo o riešenie ani obchádzanie hCaptcha; požiadavky boli bežné, bez interakcie s CAPTCHA.

- Diagnostický beh [50389571644](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50389571644) úspešne načítal 14/14 prioritných stránok: domovskú stránku, oznamy, úradnú tabuľu, zasadnutia, poslancov, komisie, dokumenty, rozpočet, zmluvy, faktúry, objednávky, spravodaj obce a ochranu ovzdušia. Výsledok: 14× HTTP 200, 0 hCaptcha.
- Tri priame PDF odkazy z úradnej tabule/zasadnutia boli stiahnuté a overené podľa PDF podpisu: 3/3 HTTP 200, 0 hCaptcha.
- Skript official_site_h96_access_probe.py a workflow .github/workflows/official-site-h96-access-probe.yml predstavujú opakovateľný read-only test. Report je uložený ako Actions artifact s 30-dňovou retenciou.
- Rozšírený audit official_site_h96_full_audit.py bol pridaný na otestovanie všetkých URL zo sitemap a všetkých odkazovaných súborov; jeho prvý beh je rozpracovaný. Kým neskončí a výsledky sa nevyhodnotia, nemožno tvrdiť, že všetkých 93/100 stránok alebo všetkých 358 príloh je dostupných.

**Pracovný záver:** H96 je najperspektívnejšia primárna cesta na získavanie originálneho obsahu oficiálneho webu. eSMAO, CUET, verejné indexy a Wayback zostávajú sekundárnymi zdrojmi na krížovú kontrolu a historické doplnenie. Produkčný denný crawler celého webu ešte nie je nasadený; ďalším krokom je cielený prírastkový zber podľa novej JSON-first architektúry, bez hromadnej archivácie originálnych príloh.


### 4.6 Zmena koncepcie: JSON textový index, nie hromadný archív (18. 12. 2026)

Používateľ rozhodol, že primárnym cieľom nie je uchovávať kópie všetkých originálnych dokumentov. Systém bude evidovať odkazy na originály a uchovávať extrahovaný text relevantných položiek v štruktúrovanom JSON. Originálne PDF/DOCX sa budú ukladať iba pri výslovne definovanej výnimke. Existujúci archív zasadnutí OZ za rok 2026 zostáva zachovaný.

Pripravené návrhové súbory: `docs/official-site-monitoring-architecture.md` a `schemas/official_site_document.schema.json`. Produkčný crawler podľa novej koncepcie ešte nie je implementovaný; najprv treba dokončiť cielenú diagnostiku príloh a pilotný zber textov.



## 15. Pilot JSON-first zberača oficiálneho webu (18. 12. 2026)

Vytvorený prvý zberač `official_site_monitor.py`, konfiguračný allow-list 12 sekcií `config/official_site_monitor.json` a workflow `.github/workflows/official-site-json-monitor.yml`. Pilot beží iba ako dry-run; neukladá baseline ani originálne prílohy.

- Run [50392138729](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50392138729): všetkých 12 stránok vrátilo HTTP 429; žiadny obsah nebol spracovaný.
- Run [50392330856](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50392330856): skript zachytil `Retry-After: 600`, vykonal iba prvú požiadavku a zvyšné stránky označil ako `not_attempted_rate_limit`. Žiadny baseline sa nevytvoril ani neposunul.
- Ochrana pred rate-limitom je potvrdená; požiadavky v konfigurácii sú spomalené na 3 sekundy a pri 429 sa beh okamžite zastaví.
- PyMuPDF 1.26.7 sa úspešne nainštaloval a importoval v izolovanom `.venv` prostredí na H96. Offline test parsera a filtra úspešne prešiel v run `50392711278`.
- Denný schedule ani produkčné `--apply` nie sú zapnuté. Server vrátil `Retry-After: 600`; ďalší živý test sa vykoná až po uplynutí limitu a bude obmedzený na prvú prioritnú stránku. Až po úspešnom overení sa rozšíri na ostatné sekcie.


## 16. Pokračovanie pilotu JSON-first zberača (19. 12. 2026)

- Kontrola logov behu `50392711278` potvrdila, že H96 dostal pri prvej stránke HTTP 429 s `Retry-After: 600`; zvyšných 11 stránok sa vôbec nekontaktovalo. Offline test parsera a filtra prešiel a PyMuPDF 1.26.7 sa nainštaloval správne. Report bol úspešne nahraný ako Actions artifact.
- Pri kontrole kódu sa zistilo, že plánovaný diagnostický parameter `--max-sources` v skripte chýbal. Bol doplnený; pri použití limitu sa beh vždy označí ako neúplný a nemôže aktualizovať baseline.
- Workflow `.github/workflows/official-site-json-monitor.yml` bol upravený tak, aby ďalší živý test kontaktoval iba prvú prioritnú stránku (`--max-sources 1`). Tým sa minimalizuje záťaž zdroja a overí sa, či predchádzajúci rate-limit už pominul.
- README bol aktualizovaný, aby presne opisoval režim jednopoložkového testu.
- **Stav overenia:** úpravy sú commitnuté; výsledok nového behu H96 treba ešte potvrdiť. Žiadny baseline nebol vytvorený ani posunutý a produkčný denný plán nie je zapnutý.


## 17. Overenie živého prístupu z H96 – úspešný pilot (19. 12. 2026)

- Beh GitHub Actions `50452079873` na self-hosted H96 skončil úspešne. Napriek tomu, že workflow bol následne upravený na jednopoložkový test, tento beh už prevzal predchádzajúcu verziu workflow a vykonal kompletný read-only test všetkých 12 prioritných stránok.
- Výsledok JSON reportu: **12/12 stránok HTTP 200**, 12 stránok s extrahovaným HTML textom, bez HTTP 429 a bez hCaptcha.
- Z 12 stránok bolo identifikovaných 157 kandidátnych príloh. Zberač dočasne stiahol 5 PDF (limit behu 5) a vo všetkých piatich získal text. Binárne originály sa trvalo neukladali; report uvádza `original_files_persisted: false`.
- Report obsahuje 166 položiek označených ako nové, pretože produkčná baseline zatiaľ neexistuje. Ide o prvotný inventár, **nie o 166 nových udalostí**. Pred nasadením denného reportovania treba položky vyhodnotiť, odfiltrovať historické a nerelevantné záznamy a pripraviť bezpečné seedovanie baseline.
- Artifact: `official-site-json-pilot`, ID `17294549392`; report má 92 754 bajtov. Overené počty: 152 položiek zostalo iba ako odkazy, 5 položiek má extrahovaný text.
- Následný beh `50452085227` už použil `--max-sources 1`: prvá stránka vrátila HTTP 200, ale workflow skončil ako failure, pretože diagnostický čiastočný beh je správne označený `complete: false` a skript vracia nenulový kód. Tento beh nemenil baseline. Pred ďalším testom upraviť workflow, aby očakávaný neúplný diagnostický beh nebol vykazovaný ako chyba, alebo používať plný read-only pilot.
- **Záver:** H96 má aktuálne funkčný prístup k všetkým 12 prioritným sekciám obecného webu. Produkčné zapisovanie JSON záznamov ani denný monitoring zatiaľ nie sú aktivované; baseline nebola zmenená.


## 18. Príprava čistých počiatočných databáz – obecný web a ŽSK (19. 12. 2026)

Cieľom je mať dva samostatné baseline registre. Prvé načítanie sa nesmie interpretovať ako stovky nových udalostí.

### Obecný web

- Pilotný inventár z 19. 12. 2026 potvrdil 12/12 prioritných stránok dostupných cez H96, 157 kandidátnych odkazov na prílohy a 5 úspešne extrahovaných PDF. Ide o inventár, nie o zoznam nových udalostí.
- Skript `official_site_monitor.py` dostal prísnejší filter: všeobecné bezpečnostné letáky sa vynechajú; historické rozpočty a plány hlavnej kontrolórky pred rokom 2025 sa nezaraďujú do baseline. Zachovávajú sa relevantné oznamy, úradné dokumenty, stavebné a environmentálne položky a novšie rozpočtové/kontrolné dokumenty.
- Diagnostický workflow bol zmenený z čiastočného testu jednej stránky na úplný read-only prechod všetkých 12 stránok. Stále nepoužíva `--apply`, takže baseline nemení.
- Po úprave filtra prvý beh zlyhal iba v offline self-teste pre nekompatibilný testovací vstup; kompatibilita bola opravená. Nový beh je vo fronte H96. Ďalší krok: skontrolovať úplný report a počty po filtri; až potom spustiť samostatný plný `--apply` baseline.
- Prvá aplikácia baseline bude explicitne tichá: všetky existujúce položky dostanú `change.kind = baseline`, report nebude obsahovať hromadný zoznam „nových“ položiek a história zmien sa nezačne plniť historickým inventárom. Túto logiku som doplnil do `official_site_monitor.py`.
- Trvalé súbory `state/official_site_seen.json` a `data/official_site/items/*.json` zatiaľ neboli vytvorené. Produkčný baseline obecného webu teda ešte nie je aktivovaný.

### ŽSK

- Existujúci `state/zsk_rss_seen.json` zostáva zachovaný; obsahuje 63 unikátnych RSS URL z prvého kompletného načítania 10 feedov.
- Skript `zsk_rss_monitor.py` teraz pripravuje doplnkový kompaktný `state/zsk_rss_catalog.json`: iba názov, URL, dátum, zdrojové feedy a tematická klasifikácia (`relevant` / `review`). Plné RSS texty sa do katalógu nekopírujú.
- Položky bez väzby na Lietavskú Lúčku, cementáreň alebo environmentálne témy sa nezaraďujú do tematického katalógu, ale zostávajú v existujúcom deduplikačnom registri, aby sa historické články znovu nehlásili.
- Workflow bol upravený tak, aby nový katalóg po úspešnom behu uložil do repozitára. Prvý beh s touto úpravou ešte prebieha/čaká na H96; existencia a obsah katalógu sa potvrdia až po jeho úspešnom dokončení.

### Bezpečnostné pravidlá pre oba baseline

1. Prvé úplné načítanie sa označí ako baseline, nie ako nové udalosti.
2. Pri neúplnom behu, HTTP 429 alebo CAPTCHA sa baseline neposúva.
3. Nearchivujú sa hromadne originálne PDF/DOCX; prednosť majú URL a stručné metadáta.
4. Text sa ukladá iba pri relevantných dokumentoch a až po overení kvality extrakcie.
5. Existujúci archív 25 PDF zo zasadnutí OZ za rok 2026 sa nemení.

**Stav k tejto aktualizácii:** logika filtrov a generovania katalógu je pripravená v kóde. ŽSK katalóg ešte čaká na potvrdenie živým behom; obecný baseline ešte nebol zapísaný. Neoznačovať prípravu za dokončenú, kým nebudú skontrolované výstupy a úspešné zápisy.


## 19. Výsledky čistenia baseline a spustenie inicializácie (19. 12. 2026)

### ŽSK – tematický katalóg potvrdený

- Beh `50468996851` skončil úspešne; všetkých 10/10 RSS feedov bolo načítaných, spolu 63 unikátnych položiek.
- Existujúci deduplikačný baseline `state/zsk_rss_seen.json` zostal zachovaný. Report uvádza 0 nových položiek a 0 nových relevantných článkov.
- Katalóg bol sprísnený tak, že relevantnosť sa posudzuje iba podľa titulku a RSS výňatku, nie celého tela stránky (to obsahovalo náhodné zmienky z pätičiek a archívov).
- Po tomto konzervatívnom filtri je `state/zsk_rss_catalog.json` čistý: 0 položiek s priamou väzbou na cementáreň/Lietavskú Lúčku alebo miestnu kvalitu ovzdušia. Nejde o chybu zberu; 63 položiek bolo načítaných úspešne, iba titulky a výňatky neobsahovali dostatočne priamu zhodu.
- Prvý katalóg s 16 položkami sa nepoužíva ako finálny, pretože obsahoval falošné zhody. Nový filter je konzervatívny a zabraňuje falošným upozorneniam.

### Obec – pilot po oprave filtra

- Beh `50468847560` skončil úspešne: 12/12 stránok HTTP 200, bez zlyhaní; 45 kandidátnych príloh, 55 pozorovaných záznamov, úplný zber.
- Filter so slovenskou diakritikou vyradil všeobecné bezpečnostné letáky a staršie rozpočtové dokumenty mimo zvoleného obdobia. Zostalo 45 kandidátnych príloh (28 odkazov bez extrakcie, 17 vhodných na extrakciu); v tomto behu bolo 5 príloh textovo extrahovaných a 40 ponechaných ako odkazy.
- Tento beh bol stále iba `dry_run`; produkčný baseline sa ním nemenil.
- Kód prvého zápisu je nastavený na tichú inicializáciu: `change.kind = baseline`, nulový zoznam nových udalostí a vytvorenie prázdneho histórického JSONL súboru. Tým sa prvý import nepremení na hromadné upozornenie.
- Workflow má teraz `contents: write`, plnú históriu Git checkoutu a po úspešnom úplnom zbere vykoná `--apply`, následne commitne registre a JSON položky. Beh `50469174100` bol spustený ešte pred poslednou opravou vytvorenia prázdneho histórického súboru; po ňom čaká novší beh `50469228316` s opravou a bezpečným rebase pushom.
- Beh `50469228316` skončil úspešne a vytvoril trvalý baseline. Commit `d46f112cd98a5442c3a131aba2aae16c59e8d830` obsahuje 55 JSON záznamov v `data/official_site/items/`, register `state/official_site_seen.json` (55 položiek), `state/official_site_latest.json` (úplný beh, `baseline_initialized=true`, 55 inicializovaných položiek, 0 zmien) a prázdny `state/official_site_history.jsonl`.
- Predchádzajúci beh `50469174100` úspešne vygeneroval baseline, ale commit zlyhal, pretože prázdny JSONL súbor ešte neexistoval. Oprava `HISTORY.touch(exist_ok=True)` a checkout s `fetch-depth: 0` sú overené v úspešnom behu `50469228316`.

### Zásada výsledného stavu

ŽSK má už zachovaný deduplikačný baseline 63 URL a prázdny, prísne tematický katalóg. Obecný web má overený čistý pilot, ale jeho trvalý baseline sa považuje za hotový až po úspešnom commite `state/official_site_seen.json`, `state/official_site_latest.json`, `state/official_site_history.jsonl` a `data/official_site/items/*.json`.


## 20. Potvrdenie čistých počiatočných databáz (19. 12. 2026)

### Obecný web – baseline aktívny

- Úplný zber cez H96: 12/12 zdrojov HTTP 200, bez zlyhaní, `complete=true`.
- Inicializovaných 55 položiek: 12 stránok a 43 unikátnych príloh.
- Stav obsahu v registri: 17 `text_extracted` (12 stránok + 5 extrahovaných príloh), 38 `link_only`.
- `state/official_site_seen.json`: 55 položiek.
- `data/official_site/items/`: 55 samostatných JSON súborov.
- `state/official_site_latest.json`: `baseline_initialized=true`, `baseline_items_initialized=55`, `changes_detected=0`.
- `state/official_site_history.jsonl`: vytvorený prázdny súbor; historický inventár sa nezapisuje ako zmeny.
- Potvrdzujúci commit: [d46f112](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/commit/d46f112cd98a5442c3a131aba2aae16c59e8d830).
- Úspešný workflow: [50469228316](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50469228316).

### ŽSK – baseline a tematický katalóg aktívne

- `state/zsk_rss_seen.json`: 63 známych URL; baseline od 18. 12. 2026 zachovaný.
- Posledná úplná kontrola: 10/10 feedov, 63 unikátnych položiek, 0 nových položiek.
- `state/zsk_rss_catalog.json`: 0 priamych zhôd podľa titulku a RSS výňatku. To znamená, že v kontrolovaných feedoch momentálne nie je titulok/výňatok priamo spájajúci Lietavskú Lúčku s cementárňou alebo kvalitou ovzdušia. Široké historické zhody sa nezaraďujú do relevantných upozornení.
- Úspešný workflow: [50468996851](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50468996851).

**Výsledok:** oba zdroje majú čistý východiskový stav. Prvé načítanie obecného webu nevytvorilo žiadne nové upozornenia; ďalšie behy majú porovnávať iba zmeny oproti tomuto baseline. ŽSK si zachováva všetky známe URL na deduplikáciu, ale do tematického katalógu a upozornení sa dostanú iba priame zhody.


## 21. Doladenie relevance dokumentov a odstránenie falošných zhôd (19. 12. 2026)

- Pri doplnení priority pre lokálne dokumenty sa ukázalo, že všeobecné pravidlo „názov obsahuje Lietavskú Lúčku“ je príliš široké: do registra pridalo päť starších všeobecných dokumentov zo sekcie Dokumenty obce.
- Týchto päť položiek bolo odstránených z `state/official_site_seen.json`, ich samostatné JSON súbory boli odstránené a falošné udalosti boli vyčistené z `state/official_site_history.jsonl`. Register aj adresár položiek sa vrátili na 55 záznamov.
- Pravidlo sa zúžilo: všeobecná zmienka o Lietavskej Lúčke už nespôsobí extrakciu ani zaradenie do monitorovaného katalógu. Dokument `List-otazky-Lietavska-Lucka.pdf` zostáva iba ako odkaz (textová extrakcia zlyhala); `Prasnost-CLL.pdf` je textovo extrahovaný a zostáva v JSON.
- Prvé načítanie textu dokumentu, ktorý bol predtým iba `link_only`, sa nepovažuje za zmenu obsahu a nevytvára upozornenie. Skutočná zmena sa vyhodnocuje až vtedy, keď existoval predchádzajúci textový hash.
- Pri súbežných aktualizáciách vznikol konflikt na rovnakých generovaných JSON súboroch. Workflow bol upravený na `git pull --rebase -X theirs`; toto pravidlo sa vzťahuje na commit vytvorený z aktuálneho úplného zberu JSON dát.
- Overovací beh `50470352253` skončil úspešne: 12/12 zdrojov HTTP 200, úplný zber, 55 položiek, 0 zmien, prázdna história. Otázkový PDF je `link_only`, prachová štúdia `Prasnost-CLL.pdf` je `text_extracted` (618 znakov). Vyradených päť širokých zhôd sa nevrátilo.
- Potvrdzujúci commit registra: [836b393](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/commit/836b3936dc7e541f0c6c5a5190a8f76bb7afc403). Úspešný workflow: [50470352253](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50470352253).


## 22. Vyčistenie repozitára a aktualizácia prevádzkovej dokumentácie (19. 12. 2026)

### Odstránené

- Odstránených 13 dokončených alebo nahradených GitHub Actions workflowov: jednorazové mapovanie/audit zasadnutí, import baseline, starý kompletný zber príloh obce, všeobecný portálový test, audit zrkadiel Pravenec/Tužina, Wayback experimenty a jednorazové diagnostiky ŽSK.
- Odstránených 43 samostatných skriptov alebo pomocných súborov, ktoré už neboli súčasťou aktívnej architektúry. Odstránené boli aj staré OCR/HTTP/RSS/Wayback probe a test skripty bez väzby na aktívne workflowy.
- Odstránený duplicitný gzip+Base64 baseline eSMAO, ktorý nevyhovoval tvaru záznamov očakávanému validátorom. Kanonickým zdrojom je teraz čitateľný `data/esmao_noticeboard_baseline_2026-12-17.json`.
- Starý všeobecný `requirements.txt` bol odstránený; aktívne workflowy inštalujú svoje závislosti priamo a explicitne.

### Zachované

- Všetkých 7 zostávajúcich workflowov: dva denné monitory, JSON-first monitor obce, dve diagnostické úlohy H96, archív zasadnutí OZ 2026 a historický audit eSMAO aktualít.
- Všetky historické dátové výstupy, JSON inventáre, diagnostické reporty, textové extrakcie, manifesty, baseline registre a archív 25 originálnych PDF.
- `municipality_crawl.py` bol po kontrole závislostí obnovený: `monitor_esmao.py` ho importuje ako runtime knižnicu pre zoznamy a detailové stránky. Nesmie sa považovať za osamotený starý crawler. `municipality_documents.py` a `municipality_ocr.py` patrili iba k vyradenému jednorazovému auditu príloh.

### Oprava zistená pri kontrole behov eSMAO

- Posledný beh `50471433695` z 19. 12. 2026 zlyhal v kroku `Validate baseline files` ešte pred otvorením webového prehliadača. Validátor hlásil 197 položiek bez platnej URL v súbore `data/esmao_noticeboard_baseline_2026-12-17.json.gz.b64`.
- Kontrola kanonického súboru `data/esmao_noticeboard_baseline_2026-12-17.json` potvrdila 197 položiek a 0 neplatných URL. Historický inventár aktualít má 113 položiek a 0 neplatných URL.
- `monitor_esmao.py` bol upravený tak, aby validoval kanonický čitateľný JSON namiesto duplicitnej gzip+Base64 reprezentácie. Dokumentácia baseline bola aktualizovaná a chybná duplicitná reprezentácia odstránená.
- **Stav opravy:** celý beh [50474114456](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50474114456) skončil úspešne. Baseline validácia aj živý zber prešli; report má `complete=true`, aktuality 9, úradná tabuľa 198, 0 chýb a 1 novú položku. Nový záznam: „Zmeny a Doplnky č. 1 Územného plánu obce Turie“ (zverejnené 18. 12. 2026). Register má 311 známych položiek a história jednu novú udalosť.
- Pri upratovaní bol obnovený `municipality_crawl.py`, pretože ide o importovanú závislosť eSMAO monitora.

### Aktuálny inventár workflowov

1. `.github/workflows/esmao-daily-monitor.yml` – denný eSMAO monitor, cloudový runner.
2. `.github/workflows/zsk-rss-monitor.yml` – denný RSS monitor ŽSK, H96 self-hosted runner.
3. `.github/workflows/official-site-json-monitor.yml` – manuálny/push JSON-first zber oficiálneho webu obce; bez denného schedule.
4. `.github/workflows/official-site-h96-access-probe.yml` – diagnostika prístupu na oficiálny web obce.
5. `.github/workflows/council-2026-archive.yml` – archív zasadnutí OZ 2026.
6. `.github/workflows/council-h96-access-probe.yml` – diagnostika prístupu k PDF zasadnutí.
7. `.github/workflows/esmao-news-archive-audit.yml` – historický inventár eSMAO aktualít.

Prevádzkové podrobnosti a mapovanie závislostí sú v [docs/repository-operations.md](docs/repository-operations.md). Stručný vstupný opis je v [README.md](README.md).

### Commity čistenia a dokumentácie

- `17c01ad` – odstránenie 13 zastaraných workflowov a ich súvisiacich jednorazových skriptov.
- `d8e32a9` – odstránenie osamotených diagnostických experimentov.
- `de0bcfe` – obnovenie runtime závislosti `municipality_crawl.py`.
- `040099c` – oprava eSMAO baseline validácie na kanonický JSON.
- `311f107` – dokumentácia formátu eSMAO baseline.
- `9e4cc7f` – odstránenie duplicitnej gzip+Base64 reprezentácie.
- `f399bbb` – nové stručné README.
- `37742d0` – nová prevádzková dokumentácia.

**Poznámka k počtom:** čistenie odstránilo 13 workflowov, 43 nepoužívaných skriptov/pomocných súborov a jednu duplicitnú baseline reprezentáciu. Všetky odstránenia sú dohľadateľné v Git histórii.


## 23. Denný plánovač oficiálneho webu obce (19. 12. 2026)

- Workflow `.github/workflows/official-site-json-monitor.yml` má nový denný plánovač `30 2 * * *` (02:30 UTC).
- V Europe/Bratislava to zodpovedá 03:30 počas zimného času a 04:30 počas letného času. Kontrola tak prebehne pred ranným prehľadom a s hodinovým odstupom pred ŽSK RSS monitorom o 03:30 UTC.
- Zachované je manuálne spustenie (`workflow_dispatch`) aj spustenie pri zmene monitorovacieho skriptu, konfigurácie alebo samotného workflowu.
- Monitor beží na H96 self-hosted runneri a pri kompletnom behu používa `--apply`, teda zapíše potvrdený stav a JSON záznamy. Pri neúplnom zbere alebo rate limite sa baseline nesmie posunúť.
- Názov workflowu bol zmenený z „pilot“ na „daily JSON monitor“, aby zodpovedal jeho produkčnému dennému účelu.
- Prvé automatické spustenie vyvolané zmenou workflowu treba skontrolovať v GitHub Actions; až jeho výsledok potvrdí, že H96 runner vykonal nový plánovač bez chyby.


## 24. Príprava monitorovania H96 (19. 12. 2026)

- Pridaný read-only diagnostický skript h96_health_probe.py a workflow .github/workflows/h96-health-probe.yml. Workflow sa spúšťa po zmene diagnostiky alebo manuálne na H96 runneri; vytvára artifact h96-health-capabilities.
- Probe zisťuje model/OS/kernel/architektúru, uptime, load average, RAM, disk, teplotné zóny, sieťové počítadlá a link state, stav systemd služby GitHub runnera, dostupnosť neinteraktívneho sudo, systemd linger a routovaciu tabuľku.
- Dokumentácia architektúry: docs/h96-monitoring-architecture.md. Aktualizované README.md a docs/repository-operations.md.
- Prvý diagnostický beh: 50477801693 (commit 6f736c50e4311ee5de78a8110e8bba55c57199e7); pri zápise do statusu je beh ešte rozpracovaný. Výsledky a možnosti H96 sa musia overiť pred inštaláciou služby.
- Zatiaľ NIE JE nasadená trvalá monitorovacia služba, historický export, verejný dashboard ani upozornenie pri výpadku. Ďalší krok: vyhodnotiť probe, potom pripraviť minimálny zásah do H96 a nezávislý cloud watchdog.


### 24.1 Výsledok H96 diagnostiky a pripravené monitorovanie (19. 12. 2026)

- Probe run 50477801693 a rozšírený test run 50478071715 skončili úspešne na H96. H96 Max X3, Debian 13 / kernel 6.18.64-meson64 / ARM64. CPU thermal a DDR thermal senzory sú dostupné; Ethernet eth0 hlási link up 1000 Mb/s. Dostupné sú load average, uptime, RAM, disk a RX/TX počítadlá. Runner systemd service je active/running.
- Pri prvom probe bola teplota CPU 48,9 °C a DDR 50,5 °C; ide o jednorazovú hodnotu, nie dlhodobý priemer.
- Runner používateľ github-runner nemá sudo (sudo príkaz nie je nainštalovaný) a systemd user lingering je vypnutý. Z toho vyplýva, že trvalú systemd službu musí jednorazovo nainštalovať root cez SSH.
- Pripravený collector h96_monitor.py, root inštalátor scripts/install_h96_monitor.sh, systemd oneshot/timer generovaný inštalátorom (interval 5 minút), archivátor scripts/archive_h96_metrics.py a workflow .github/workflows/h96-telemetry-archive.yml (každú hodinu o HH:05 UTC). Lokálne raw dáta majú 30-dňovú retenciu; do GitHubu sa exportuje najviac jedna vzorka za hodinu.
- Pripravený dashboard site/h96/index.html a cloudový watchdog .github/workflows/h96-dashboard-watchdog.yml (každých 15 minút). Watchdog používa H96 canary job + cloudový job; vyhýba sa runner-list API, ktoré GITHUB_TOKEN nemá oprávnenie volať. Pri dlhšie nedostupnom canary jobe vytvorí jednu GitHub Issue a pri obnovení ju uzavrie.
- Dashboard deploy cez GitHub Pages ešte čaká na potvrdenie, že Pages je pre repozitár povolené. Priame push/SMS upozornenie zatiaľ nie je nakonfigurované; prvá verzia používa GitHub Issues notifikácie.
- Kód bol pridaný do repozitára. Collector a archivačný skript prešli testom v H96 workflow run 50478071715; samotná trvalá služba ešte nie je nainštalovaná. Ďalší krok: overiť cloud watchdog/deploy a potom jednorazová root inštalácia cez SSH.


### 24.2 Publikovanie dashboardu a watchdog

- Cloudový watchdog používa Actions job na H96 ako canary; GITHUB_TOKEN nemá administration:read na priamy runner-list endpoint, preto sa dostupnosť overuje stavom canary jobu.
- Pri nedostupnosti po krátkom kontrolnom intervale vznikne jedna GitHub Issue priradená vlastníkovi repozitára; po úspešnom návrate H96 sa incident uzavrie.
- Prvý test deployu 50478154509 potvrdil, že GitHub Pages pre repozitár nie je povolené (404 Get Pages site). Workflow bol upravený tak, aby watchdog zostal aktívny a deploy preskočil, kým Pages nebude aktivované.
- Na zverejnenie stránky treba raz v GitHub Settings → Pages nastaviť Source na GitHub Actions. Po tejto zmene ďalší 15-minútový beh vykoná deploy.
- Upozornenie je GitHub Issue priradená vlastníkovi repozitára; email/push doručenie závisí od používateľských GitHub notifikácií.


### 24.3 Ochrana diagnostických výstupov

- Z verejného diagnostického JSON bol odstránený výpis routovacej tabuľky, aby sa interné LAN adresy nedostávali do Actions logov/artifactov.
- Staršie probe/watchdog behy s týmto diagnostickým výpisom boli odstránené vrátane logov a artifactov; ponechaný je iba úspešný probe po sanitizácii (run 50478683254).
- Jednorazový cleanup workflow bol po použití odstránený.


### 24.4 Overenie komponentov (19. 12. 2026)

- Rozšírený H96 test run 50479001732 skončil úspešne: diagnostika, zberač v dočasnom adresári, hodinový export, zostavenie dashboard JSON a syntax inštalačného skriptu prešli.
- Cloud watchdog run 50478895127 skončil úspešne. Pages deploy sa preskočil, pretože GitHub Pages ešte nie je aktivované.
- Dashboard teraz preberá aktuálny latest.json z H96 canary artifactu (ak je trvalý zberač nainštalovaný) a dopĺňa ho hodinovou históriou. Bez nainštalovaného zberača zobrazí poslednú archivovanú vzorku alebo stav bez dát.
- H96 stále potrebuje jednorazovú root inštaláciu cez SSH; verejná stránka potrebuje aktiváciu GitHub Pages.

## 25. Presun denného spúšťania obecného webu a ŽSK na H96 (21. 12. 2026)

### Dôvod zmeny
- GitHub schedule pre obecný monitor (30 2 * * *) aj ŽSK RSS (30 3 * * *) spúšťal behy s približne šesťhodinovým oneskorením; 21. 12. neboli včas dostupné nové plánované behy.
- H96 runner bol pritom aktívny a prijímal iné úlohy. Problém bol v spoľahlivosti GitHub plánovača, nie v samotných zberných skriptoch.

### Zmeny v repozitári
- Odstránené schedule udalosti z .github/workflows/official-site-json-monitor.yml a .github/workflows/zsk-rss-monitor.yml.
- Zachované workflow_dispatch aj automatické spustenie pri relevantnej zmene kódu.
- Pridaný scripts/h96-dispatch-monitor.sh: spustí konkrétny workflow cez GitHub CLI, vyhľadá ID nového behu, čaká na jeho dokončenie, kontroluje success a pri zlyhaní/timeout opakuje spustenie najviac 3-krát.
- Pridaný scripts/install_h96_job_timers.sh a štyri systemd jednotky.
- official-site-monitor.timer – denne 03:30 Europe/Bratislava.
- zsk-rss-monitor.timer – denne 04:30 Europe/Bratislava.
- Timeout jedného pokusu: 40 minút pre obec, 20 minút pre ŽSK. Medzi opakovanými pokusmi je 60 sekúnd.
- Persistent=true umožní vykonať zmeškaný beh po reštarte H96.
- Aktualizované README a prevádzková dokumentácia.

### Nasadenie – čaká na vykonanie na H96
- Súbory a workflow zmeny sú uložené vo vetve main.
- Na H96 treba zabezpečiť GitHub CLI (gh) a autentifikáciu používateľa github-runner s oprávnením Actions: write pre tento repozitár. Token sa nesmie ukladať do repozitára ani posielať v chate.
- Potom ako root spustiť:
  cd /opt/actions-runner/_work/lietavska-lucka-monitor/lietavska-lucka-monitor
  git pull --ff-only origin main
  bash scripts/install_h96_job_timers.sh
- Kým sa inštalácia na boxe a autentifikácia nepotvrdia, nové časovače ešte nemožno považovať za aktívne. Po nasadení overiť systemctl list-timers a skúšobne spustiť obe service jednotky; následne kontrolovať GitHub Actions run IDs a ich výsledok.

### Dôležité prevádzkové rozlíšenie
Tieto dva časovače riadia výhradne zber JSON údajov z oficiálneho webu obce a RSS ŽSK. Nesúvisia s päťminútovým H96 telemetrickým timerom ani so samostatným JSON senzorov kvality ovzdušia.

## 26. Spoločná záložná OCR vrstva Tesseract (22. 12. 2026)

### Rozsah nasadenia

- Pridaná spoločná knižnica `ocr_fallback.py`: kontrola kvality textu, Tesseract OCR pre obrázkové bajty a OCR po jednotlivých stranách PDF s renderovaním cez PyMuPDF.
- Jazykový model `slk+eng`. Natívny text sa zachováva; OCR sa spúšťa iba na stranách, kde natívna extrakcia chýba alebo je zjavne nekvalitná. Čiastočný výsledok sa označuje ako `text_partial`, nie ako plne úspešná extrakcia.
- `official_site_monitor.py`: Tesseract fallback pre prioritné PDF a vybrané obrázkové prílohy; `ocr_enabled` sa mení na true a report uvádza engine/jazyk/politiku.
- `enrich_esmao_documents.py`: rovnaký fallback pri nových PDF aj obrázkových prílohách eSMAO.
- `council_2026_archive.py`: existujúci RapidOCR zostáva prvou OCR metódou; Tesseract je nezávislá záloha pri chybe alebo nízkej kvalite výsledku RapidOCR.
- ŽSK RSS monitor v aktuálnom rozsahu spracúva HTML/RSS text a nemá PDF/obrázkovú OCR vetvu, preto sa nemenil.

### Nasadenie runtime

- H96 nemá sudo a systémový Debian sa nesmie meniť. Pridaný `scripts/bootstrap_tesseract.sh` rozbaľuje Debian balíky Tesseract, slovenské tréningové dáta a závislosti do používateľského adresára bez root práv.
- Overovací Actions beh `51073567429` na H96 potvrdil Tesseract 5.5.0, Leptonica 1.84.1 a dostupné jazyky `eng`, `osd`, `slk`. Inštalácia je v používateľskom priestore; systémové balíky H96 sa nemenili.
- Cloudové workflowy eSMAO a archívu zasadnutí inštalujú `tesseract-ocr` a `tesseract-ocr-slk` cez apt.
- Samostatný Google Apps Script a samostatný GitHub účet/repozitár `prachvlucke` nie sú dostupné cez aktuálne pripojenie; tieto zdroje neboli zmenené. Ranný dátový repozitár obsahuje výstupné JSON, nie zdrojový extrakčný skript.

### Overenie a otvorené body

- Reálny problémový skenovaný PDF „List otázok – Lietavská Lúčka“ bol úspešne prečítaný Tesseractom na cloudovom runneri: 2/2 strany, približne 4 510 znakov, slovenčina `slk+eng`.
- H96 runtime test potvrdil dostupnosť Tesseractu a slovenského modelu bez sudo. Nasledujúce produkčné behy musia ešte potvrdiť integráciu v obecnom a eSMAO monitoringu a druhú zálohu v archíve OZ.
- OCR nie je bezchybný pre právne citlivé čísla, tabuľky, pečiatky a podpisy. Zdrojový PDF zostáva autoritatívny; pri neúplnom OCR sa zachová dôvod, názov a originálny odkaz.


### 26.1 Potvrdenie nasadenia a reálneho spracovania (22. 12. 2026)

- **Obecný web / H96:** workflow `51074366836` skončil úspešne. Tesseract 5.5.0 a jazyk `slk` boli dostupné na H96 bez sudo; PyMuPDF 1.26.7 a offline self-test prešli. Problematický skenovaný dokument `List-otazky-Lietavska-Lucka.pdf` (originál `https://www.lietavskalucka.sk/download_file_f.php?id=2399172`) bol spracovaný priamo na H96: `content_status=text_extracted`, `extraction_method=tesseract`, 4 440 znakov, bez zvyšných chybových poznámok. Záznam: `data/official_site/items/f17e5b9be376a2b4f948.json`.
- **Obecný web / následná kontrola:** workflow `51075753389` skončil úspešne; opravený self-test aj celý monitorovací beh prešli. Dokument už bol uložený a ďalší beh ho nemusel opätovne sťahovať.
- **eSMAO:** workflow `51076589056` skončil úspešne po doplnení podpory PDF aj obrázkových príloh. Tesseract 5.3.4 a `slk` boli nainštalované na Ubuntu runneri; jediná aktuálna príloha už mala platný text, preto OCR nebolo potrebné. Opravené aj bezpečné synchronizovanie commitov výsledkov po konflikte s paralelným H96 zápisom.
- **Archív zasadnutí OZ 2026:** workflow `51074380716` skončil úspešne. Všetkých 25/25 dokumentov a 162/162 strán má úplný text (286 004 znakov). V tomto behu stačila natívna extrakcia na 160 stranách a RapidOCR na 2 stranách; Tesseract záloha bola pripravená, ale nebolo potrebné ju spustiť.
- Dočasné diagnostické workflowy pre OCR runtime boli odstránené; zostali iba produkčné integračné zmeny.
- Priame OCR obrázkov je dostupné cez spoločnú funkciu `extract_image_text`; v aktuálnych aktívnych monitorovacích dátach sa nenašla samostatná obrázková príloha, na ktorej by bolo potrebné vykonať produkčný test.


## 26.2 Rozšírenie ŽSK RSS o PDF a OCR (22. 12. 2026)

- ŽSK RSS monitoring teraz vyhľadáva PDF odkazy priamo v RSS popise/obsahu aj na stránke nového článku; podporuje aj položku, ktorej cieľový odkaz je priamo PDF.
- Spracúvajú sa iba nové RSS položky. Na jeden článok sa spracuje najviac päť PDF, s limitom 25 MiB a 40 strán na dokument; pôvodné PDF sa neukladajú do repozitára.
- Extrakcia používa PyMuPDF pre vložený text a spoločnú knižnicu `ocr_fallback.py` na Tesseract OCR strán, kde chýba použiteľná textová vrstva. Jazyk `slk+eng`; čiastočné/neúspešné výsledky majú samostatný stav.
- Workflow `.github/workflows/zsk-rss-monitor.yml` pripravuje Tesseract v používateľskom priestore H96 bez sudo, inštaluje PyMuPDF a vykonáva syntax/PDF-link self-test. Časový limit jobu je 20 minút.
- Extrahované texty, URL originálov, stav a metóda extrakcie sa ukladajú do `state/zsk_rss_documents.json` (max. 500 posledných dokumentov); denný report JSON/Markdown uvádza nájdené PDF a text. Nový text dokumentu sa zohľadňuje aj pri tematickej klasifikácii článku.
- Zmeny v kóde: `zsk_rss_monitor.py`, workflow `.github/workflows/zsk-rss-monitor.yml`. Prvý produkčný beh po zmene je vo fronte GitHub Actions; až po jeho úspešnom dokončení bude možné potvrdiť živé overenie PDF toku. Bežný RSS zber a existujúci baseline zostávajú zachované.


## 27. Spoločná fronta a časový odstup dátových zberov (22. 12. 2026)

- Všetkých päť aktívnych workflowov, ktoré zbierajú alebo zapisujú monitorovacie/archívne dáta, používa spoločnú workflow-level concurrency skupinu `lietavska-lucka-data-collection`: ŽSK RSS, obecný JSON monitoring, eSMAO denný monitor, historický audit eSMAO a archív zasadnutí OZ 2026.
- Nastavenie `queue: max` zachováva až 100 čakajúcich behov namiesto predvoleného nahrádzania čakajúceho behu novším. GitHub ich spracúva postupne; poradie je podľa času zaradenia do concurrency skupiny, nie je garantované podľa času dispatchu.
- Každý workflow po získaní spoločného zámku čaká 90 sekúnd pred prvým dátovým krokom. Tým je medzi začiatkom dátových zberov minimálne 90-sekundový odstup a počas celého behu sa ďalší zber nepustí.
- Archív zasadnutí OZ drží zámok počas oboch nadväzujúcich jobov (stiahnutie PDF aj extrakcia/OCR), aby sa do toho nevložil iný zapisujúci proces.
- Diagnostické access-probe workflowy a H96 Pages deploy nemenia monitorovacie dáta, preto nie sú súčasťou tejto fronty.
- Overenie konfigurácie: všetkých päť YAML súborov bolo aktualizovaných v jednom commite `efd96f2`. Ďalšie spustené behy treba skontrolovať v Actions, aby sa potvrdilo správanie fronty aj časového odstupu naživo.


## 28. Porovnávanie textových zmien na relevantných weboch (24. 12. 2026)

### Cieľ
Oddeliť objektívne technické zistenie rozdielu od jeho významovej interpretácie. Python určuje, čo sa v texte zmenilo; ChatGPT vysvetľuje, čo zmena znamená a či je dôležitá pre obyvateľov.

### Implementované v repozitári
- Pridaná spoločná knižnica `change_diff.py`: normalizácia textu, presné pridané/odstránené riadky a unified diff.
- **Oficiálny web obce:** `official_site_monitor.py` pri zmene hash-u stránky načíta predchádzajúci úplný text zo `data/official_site/items/<item_id>.json` a vytvorí záznam s textom pred/po. Platí pre stránky, ktorých text je uložený a ktoré sa úspešne načítajú.
- **ŽSK:** `zsk_rss_monitor.py` uchováva textové snapshoty RSS položiek a pri zmene titulku/popisu/obsahu vytvorí diff; nové články sa tiež pripravia ako vstup na interpretáciu.
- **eSMAO:** `monitor_esmao.py` porovnáva detaily existujúcich záznamov s uloženými snapshotmi v `data/monitor/item_snapshots.json`; nové a zmenené položky sa pridávajú do fronty.
- Všetky tri zdroje zapisujú do `state/change_analysis_pending.json`, ktorý obsahuje zdroj, ID, názov, URL, kategóriu, celý predchádzajúci a aktuálny text, presný diff a stav `pending_chatgpt`.
- Workflowy boli doplnené o kontrolu syntaxe a jednoduchý self-test diff modulu; zapisujú spoločnú frontu do repozitára.
- Aktualizované README, prevádzková dokumentácia a architektúra monitoringu.

### Dôležité hranice
- Táto zmena zabezpečuje **technické porovnanie a prípravu podkladov**. Automatické volanie modelu ChatGPT z GitHub Actions nie je nakonfigurované a žiadny API kľúč sa do repozitára nepridáva.
- Automatizácia ChatGPT **Ranný prehľad Lietavská Lúčka** bola 24. 12. 2026 aktualizovaná: pri každom rannom behu má načítať `state/change_analysis_pending.json`, interpretovať úplné texty pred/po a v reporte uviesť iba vecné zmeny.
- Po úspešnom spracovaní má ranná úloha označiť záznamy ako `interpreted` cez GitHub connector, bez mazania textov a histórie. Ak aktualizácia fronty zlyhá, má to uviesť v diagnostike.
- Pri eSMAO sa teraz porovnávajú texty detailových stránok sledovaných sekcií Aktuality a Úradná tabuľa. Samostatné opakované sťahovanie už spracovaných PDF sa nepridáva; tým zostáva zachované pravidlo nesťahovať bezdôvodne rovnaké prílohy.
- ŽSK sleduje zmeny dostupné v RSS titulku/popise/obsahu a textoch nových PDF. RSS nepokrýva všetky webové stránky a dokumenty ŽSK.
- Pri prvom vytvorení snapshotu sa existujúce záznamy nastavia ako východiskový stav; staré zmeny sa spätne nehlásia. Pri neúplnom behu sa snapshot/baseline neposúva.

### Overenie
- Kód a workflow zmeny boli uložené do vetvy `main`.
- Automatické produkčné behy po týchto úpravách ešte treba skontrolovať v GitHub Actions. Až ich úspešný výsledok potvrdí živé porovnávanie a zápis fronty.

## 2026-12-24 – oddelené fronty obsahových zmien

- Odstránené priame zápisy troch monitorov do spoločného `state/change_analysis_pending.json`.
- Obecný monitor zapisuje výhradne do `state/pending/official_site.json`.
- ŽSK RSS monitor zapisuje výhradne do `state/pending/zsk_rss.json`.
- eSMAO monitor zapisuje výhradne do `state/pending/esmao.json`.
- Všetky tri JSON súbory sú inicializované a verzované v repozitári; každý proces tak má vlastný súbor a nevzniká kolízia pri súbežnom zápise do spoločného frontového JSON.
- Workflowy pridávajú do commitu iba vlastnú frontu a vlastné výstupné adresáre; odstránený bol neúčinný `sleep 90`. Checkout má explicitné `clean: true`, aby sa odstránili zvyšky necommitnutých súborov v trvalom H96 workspace.
- Spoločná concurrency skupina `lietavska-lucka-data-collection` zostáva zachovaná, aby sa zápisy do jedného repozitára radili za sebou.
- Ranná automatizácia „Ranný prehľad Lietavská Lúčka“ bola aktualizovaná: načítava tri samostatné fronty a spracováva ich oddelene podľa zdroja. Starý spoločný súbor je ponechaný iba ako prechodný zdroj pre už existujúce čakajúce záznamy; jeho neexistencia už nie je chyba.
- Základné výstupy zostávajú samostatné: `state/official_site_latest.json`, `state/zsk_rss_latest.json`, `data/monitor/latest.json`.
- Overenie: všetky tri monitorovacie skripty a workflowy obsahujú nové cesty; inicializačné JSON súbory sú dostupné. Automatické behy po zmenách boli spustené cez GitHub push; ich finálne výsledky treba overiť po dokončení fronty.
