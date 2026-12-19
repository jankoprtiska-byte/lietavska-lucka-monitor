# Monitoring Lietavská Lúčka a ŽSK

Projekt na automatické sledovanie nových oznamov, úradných dokumentov a relevantných informácií o Lietavskej Lúčke, najmä v súvislosti s plánovanou cementárňou a kvalitou ovzdušia.

## Aktuálny stav

Projekt už nie je iba v diagnostickej fáze. Sú nasadené dva samostatné denné monitory a je dokončený historický archív zasadnutí OZ za rok 2026:

- **eSMAO – obecné novinky a úradná tabuľa:** denný prírastkový monitoring beží na cloudovom GitHub Actions runneri.
- **Žilinský samosprávny kraj (ŽSK):** denný RSS monitoring beží na domácom H96 Max X3 so self-hosted GitHub Actions runnerom.
- **Obecné zastupiteľstvo 2026:** všetkých 25 publikovaných PDF z 8 zasadnutí je uložených v repozitári a textovo spracovaných (162 strán, bez chýb).

Oba denné monitory ukladajú stav a posledné výsledky do repozitára. Prvý úspešný beh ŽSK monitora vytvoril východiskový zoznam 63 unikátnych článkov. Prvý potvrdený úspešný beh eSMAO monitora skontroloval 9 aktualít a 197 položiek úradnej tabule bez chýb a bez nových položiek.

Výsledok ŽSK RSS monitoringu je integrovaný do existujúcej rannej úlohy ChatGPT. Prvé reálne ranné načítanie tejto integrácie ešte treba overiť. Integrácia eSMAO reportu do rannej úlohy zatiaľ nie je potvrdená.

Podrobný technický stav, výsledky auditov, obmedzenia a pracovný plán sú v dokumente [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Sledované zdroje

- [eSMAO – Novinky](https://lietavskalucka.esmao.sk/cms/novinky/zoznam?CompanyOwnerID=1323)
- [eSMAO – Úradná tabuľa](https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam)
- [Oficiálny web obce Lietavská Lúčka](https://lietavskalucka.sk/)
- [Žilinský samosprávny kraj](https://zilinskazupa.sk/)
- RSS kanály ŽSK a verejné archívne zdroje podľa dostupnosti

Oficiálny web obce je ako celok pokrytý iba čiastočne: viaceré bežné stránky a registre blokuje hCaptcha. Archív zasadnutí OZ za rok 2026 je však kompletný; všetkých 25 PDF sa podarilo získať z domácej siete cez H96 a spracovať bez obchádzania CAPTCHA. RSS monitoring ŽSK takisto nepokrýva všetky PDF, uznesenia a zápisnice, preto zostáva dôležitá aj doplnková kontrola oficiálneho webu.

## Nová koncepcia monitorovania obecného webu

Primárnym výstupom budú **odkazy na originály a štruktúrované textové záznamy JSON**, nie kópie všetkých súborov. Text dokumentu sa uloží do JSON iba vtedy, keď patrí do sledovaného rozsahu a jeho obsah sa podarí spoľahlivo získať. Originálne PDF/DOCX sa štandardne nearchivujú; výnimkou sú už existujúce historické archívy a osobitne schválené dôležité dokumenty. Podrobnosti: [architektúra monitorovania](docs/official-site-monitoring-architecture.md) a [JSON Schema](schemas/official_site_document.schema.json).

### Pilotný zberač oficiálneho webu (H96)

- Skript: [official_site_monitor.py](official_site_monitor.py)
- Povolený zoznam 12 prioritných sekcií: [config/official_site_monitor.json](config/official_site_monitor.json)
- Workflow: [official-site-json-monitor.yml](.github/workflows/official-site-json-monitor.yml)
- Výstup pilotu: `diagnostics/official_site_pilot.json` (Actions artifact)

Pilot je zatiaľ iba v režime dry-run; baseline nemení. Po úspešnom jednorazovom teste prístupu 12/12 stránok sa pripravuje plný read-only prechod na všetkých 12 prioritných sekciách. Filter baseline vynecháva všeobecné bezpečnostné letáky a historické rozpočty/plány kontrolórky pred rokom 2025; zachováva len primerane relevantné odkazy a metadáta. Tento prechod zatiaľ nemení produkčný baseline. Pri HTTP 429 rešpektuje `Retry-After` a okamžite zastaví ďalšie požiadavky. Originálne prílohy sa nearchivujú.

## Denné monitory a výstupy

### eSMAO

- Workflow: [eSMAO Daily Monitor](.github/workflows/esmao-daily-monitor.yml)
- Skript: [monitor_esmao.py](monitor_esmao.py)
- Posledný report: [data/monitor/latest.json](data/monitor/latest.json)
- Register známych položiek: [data/monitor/known.json](data/monitor/known.json)
- História nových položiek: [data/monitor/history.json](data/monitor/history.json)

Monitor sleduje obecné novinky a úradnú tabuľu. Register známych položiek aktualizuje iba pri kompletnom behu; pri neúplnom behu sa baseline neposúva.

### ŽSK

- Workflow: [ZSK Daily RSS Monitor](.github/workflows/zsk-rss-monitor.yml)
- Skript: [zsk_rss_monitor.py](zsk_rss_monitor.py)
- Posledný report v Markdown: [state/zsk_rss_latest.md](state/zsk_rss_latest.md)
- Posledný report v JSON: [state/zsk_rss_latest.json](state/zsk_rss_latest.json)
- Register spracovaných článkov: [state/zsk_rss_seen.json](state/zsk_rss_seen.json)\n- Tematický katalóg relevantných a na kontrolu určených položiek: `state/zsk_rss_catalog.json` (metadáta bez plných RSS textov).

Monitor kontroluje 10 RSS adries, deduplikuje články a porovnáva ich s trvalým registrom už spracovaných položiek.

## Archív zasadnutí obecného zastupiteľstva 2026

- **Originálne PDF:** [data/council_2026_pdfs_2026.zip](data/council_2026_pdfs_2026.zip) – 25 súborov, 7 247 452 bajtov v ZIP archíve.
- **Textový archív:** [data/council_2026_text.json](data/council_2026_text.json) – úplný text 25/25 dokumentov, 162/162 strán, 286 226 znakov, bez chýb.
- **Manifest:** [data/council_2026_seed.json](data/council_2026_seed.json) – dátumy, názvy, zdrojové URL, SHA-256 a stav úplnosti.
- **Workflow:** [council-2026-archive.yml](.github/workflows/council-2026-archive.yml) – sťahovanie z domáceho H96 a textová extrakcia na cloudovom runneri.

Archivované zasadnutia: 9. 2., 13. 4., 27. 4., 29. 6., 7. 9., 12. 10., 17. 11. a 14. 12. 2026. Pri zasadnutí 14. 12. 2026 oficiálna stránka uvádza pozvánku, uznesenia a dochádzku; samostatná zápisnica nie je zverejnená.

## Technické prostredie

- **eSMAO monitor:** GitHub Actions runner `ubuntu-24.04`.
- **ŽSK RSS monitor:** domáci H96 Max X3, Amlogic S905X3, 4 GB RAM / 64 GB eMMC.
- **Operačný systém H96:** Debian GNU/Linux 13 (Trixie), spustený z USB; interné eMMC zostáva nedotknuté.
- **Runner H96:** GitHub Actions self-hosted runner v2.339.1, architektúra ARM64, neprivilegovaný používateľ `github-runner`.

## Zásady monitorovania

- Nové položky odlišovať od už známych pomocou stabilných identifikátorov alebo URL.
- Pri každom behu zaznamenať čas kontroly, stav zdrojov, nové položky a chyby.
- Pri neúplnom behu neposúvať východiskový register.
- Rozlišovať medzi stavom „nenašlo sa nič nové“ a stavom „zdroj sa nepodarilo skontrolovať“.
- Odkaz, získaný text a uložený originálny súbor sú tri odlišné stavy; originál sa štandardne neukladá.
- Pri PDF evidovať úspešnosť stiahnutia, extrakcie textu a prípadného OCR.
- hCaptcha neobchádzať; blokované zdroje označiť ako nedostupné a hľadať povolené alternatívne zdroje.
- Do repozitára nikdy nevkladať API kľúče, tokeny, heslá ani iné tajomstvá.

## Diagnostika ŽSK z domáceho runnera

Dňa 18. 12. 2026 sa z H96 runnera úspešne otestoval prístup na web ŽSK. RSS kanály a WordPress sitemap boli dostupné; WordPress REST API vracalo 404 a HTML odpovede obsahovali reCAPTCHA.

Podrobnosti sú v [diagnostickom zázname](diagnostics/ZSK_H96_ACCESS_2026-12-18.md). Samostatná [analýza RSS](diagnostics/ZSK_RSS_ANALYSIS_2026-12-18.md) zdokumentovala 16 testovaných URL variantov, 14 úspešných feedov a 63 unikátnych položiek.

## Dôležité obmedzenia a otvorené úlohy

- Obsah oficiálneho webu obce nie je kompletne pokrytý pre prekážky hCaptcha.
- Historický archív zasadnutí OZ za rok 2026 je kompletný. Samostatný denný prírastkový monitoring budúcich zasadnutí ešte nie je nasadený.
- Načítanie eSMAO gzip+Base64 baseline je opravené. Workflow teraz pred každým monitoringom vykoná samostatnú kontrolu baseline súborov; úspešnosť tohto nového validačného kroku treba potvrdiť pri najbližšom behu.
- Treba overiť prvé reálne ranné načítanie ŽSK reportu v ChatGPT a rozhodnúť o integrácii eSMAO reportu.

Aktuálne úlohy a podrobnosti sú vedené v [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Oddelenie projektov

Tento repozitár je samostatný monitorovací a archivačný projekt. Samotná ranná úloha „Ranný prehľad – Lietavská Lúčka“ beží v ChatGPT; tento repozitár nie je jej backendom. Projekt je oddelený od repozitára `ranna-uloha-data` a nesmie meniť jeho súbory.


## Priamy prístup na oficiálny web cez H96

Dňa 18. 12. 2026 domáci H96 Max X3 úspešne načítal 14/14 prioritných stránok a 3/3 testované PDF. Rozšírený audit sitemap následne otestoval 94 URL stránok: 85 vrátilo HTML, 9 malo iný výsledok; hCaptcha sa nezistila. Z 85 stránok sa identifikovalo 731 jedinečných odkazov na súbory, ale kontrola príloh skončila pri všetkých ako sieťová chyba; tento výsledok nepotvrdzuje ich dostupnosť. [Diagnostický beh](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50389744687). H96 zostáva primárnym kandidátom na zber; pred produkčným nasadením treba upraviť a zúžiť test príloh.


## Počiatočné databázy – stav k 19. 12. 2026

- **ŽSK:** deduplikačný baseline obsahuje 63 známych RSS URL z 10 úspešne kontrolovaných feedov. Tematický katalóg `state/zsk_rss_catalog.json` používa prísny filter podľa titulku a RSS výňatku; pri poslednej úplnej kontrole nebola nájdená žiadna priama zhoda na cementáreň/Lietavskú Lúčku alebo miestnu kvalitu ovzdušia. Široké historické zhody sa nepovažujú za relevantné upozornenia.
- **Obec:** čistý baseline je už zapísaný. Úplný zber 12/12 stránok vytvoril 55 JSON záznamov (12 stránok a 43 unikátnych príloh); 5 príloh má extrahovaný text (vrátane prachovej štúdie `Prasnost-CLL.pdf`); otázkový dokument `List-otazky-Lietavska-Lucka.pdf` zostáva ako odkaz, pretože textová extrakcia zlyhala. Register má 55 položiek, `baseline_initialized=true` a 0 nových upozornení pri inicializácii. [Potvrdzujúci commit](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/commit/d46f112cd98a5442c3a131aba2aae16c59e8d830).
- **Originálne prílohy sa hromadne nearchivujú.** Ukladajú sa metadáta, URL a text iba pri obmedzenom počte relevantných dokumentov.
- Podrobný stav, čísla behov a otvorené kroky: [PROJECT_STATUS.md](PROJECT_STATUS.md).
