# Monitoring Lietavská Lúčka a ŽSK

Repozitár na prírastkové sledovanie obecných oznamov, úradných dokumentov a relevantných informácií Žilinského samosprávneho kraja (ŽSK), najmä v súvislosti s cementárňou a kvalitou ovzdušia v Lietavskej Lúčke.

## Aktuálny stav

- **eSMAO:** denný monitor je naplánovaný na 03:30 UTC na cloudovom GitHub Actions runneri. Po oprave baseline prešiel beh [50474114456](https://github.com/jankoprtiska-byte/lietavska-lucka-monitor/actions/runs/50474114456) úspešne: 9 aktualít, 198 položiek úradnej tabule, 0 chýb a 1 nová položka.
- **ŽSK RSS:** denný monitor beží o 03:30 UTC na self-hosted runneri H96. Posledný overený beh 19. 12. 2026: 10/10 feedov, 63 unikátnych položiek, bez nových článkov a bez chyby.
- **Oficiálny web obce:** JSON-first monitor má aktívny baseline s 55 položkami. Posledný overený beh 19. 12. 2026 skončil úspešne. Od 19. 12. 2026 je nastavený denný plánovač o 02:30 UTC (03:30 v zime / 04:30 v lete, Europe/Bratislava), okrem manuálneho spustenia a spustenia pri zmene kódu/konfigurácie.
- **Zasadnutia OZ 2026:** historický archív je kompletný – 25 PDF, 162 strán textu. Denné sledovanie budúcich zasadnutí zatiaľ nie je nasadené.

Podrobný stav, známe obmedzenia a história zmien sú v [PROJECT_STATUS.md](PROJECT_STATUS.md). Praktické informácie o spúšťaní a súboroch sú v [prevádzkovej dokumentácii](docs/repository-operations.md).

## Aktívne GitHub Actions workflowy

| Workflow | Spúšťanie | Účel |
|---|---|---|
| [eSMAO daily monitor](.github/workflows/esmao-daily-monitor.yml) | denne 03:30 UTC, manuálne a pri zmene kódu/baseline | Nové aktuality a položky úradnej tabule |
| [ŽSK RSS monitor](.github/workflows/zsk-rss-monitor.yml) | denne 03:30 UTC, manuálne, pri zmene skriptu | Deduplikácia 10 RSS feedov a tematické zmeny |
| [Official website JSON monitor](.github/workflows/official-site-json-monitor.yml) | denne 02:30 UTC, manuálne a pri zmene monitorovacieho kódu/konfigurácie | Úplný zber 12 prioritných sekcií, porovnanie s baseline a zápis JSON |
| [Official website H96 access probe](.github/workflows/official-site-h96-access-probe.yml) | manuálne a pri zmene diagnostického skriptu | Read-only diagnostika prístupu na obecný web |
| [Council 2026 archive](.github/workflows/council-2026-archive.yml) | manuálne a pri zmene archivačného skriptu | Stiahnutie overených PDF cez H96 a extrakcia textu na cloudovom runneri |
| [eSMAO news archive audit](.github/workflows/esmao-news-archive-audit.yml) | manuálne a pri zmene archivačného skriptu | Obnova historického inventára aktualít |
| [Council H96 access probe](.github/workflows/council-h96-access-probe.yml) | manuálne | Diagnostika prístupu k archívu zasadnutí |

**Počet workflowov: 7.** Ostatné jednorazové workflowy a nepoužívané diagnostické skripty boli odstránené; ich užitočné JSON, Markdown a textové výsledky zostali zachované.

## Hlavné dátové výstupy

### eSMAO
- Skript: [monitor_esmao.py](monitor_esmao.py)
- Zoznam známych položiek: [data/monitor/known.json](data/monitor/known.json)
- Posledný report: [data/monitor/latest.json](data/monitor/latest.json)
- História nových položiek: [data/monitor/history.json](data/monitor/history.json)
- Kanonický baseline úradnej tabule: [data/esmao_noticeboard_baseline_2026-12-17.json](data/esmao_noticeboard_baseline_2026-12-17.json)
- Historický inventár aktualít: [data/esmao_news_archive_inventory_2026.json](data/esmao_news_archive_inventory_2026.json)

Monitor pred každým behom overuje oba baseline súbory. Ak je zber neúplný, register známych položiek sa neposúva. Skript [municipality_crawl.py](municipality_crawl.py) je spoločná knižnica funkcií pre eSMAO monitor (zoznamy, detailné stránky); nie je to samostatný aktívny workflow.

### ŽSK
- Skript: [zsk_rss_monitor.py](zsk_rss_monitor.py)
- Posledný report: [state/zsk_rss_latest.json](state/zsk_rss_latest.json) a [state/zsk_rss_latest.md](state/zsk_rss_latest.md)
- Deduplikačný register: [state/zsk_rss_seen.json](state/zsk_rss_seen.json)
- Tematický katalóg: [state/zsk_rss_catalog.json](state/zsk_rss_catalog.json)

Register zachováva všetky spracované RSS URL, aby sa historické články znovu nehlásili. Tematický katalóg používa prísny filter podľa titulku a RSS výňatku; prázdny katalóg neznamená neúspešný zber.

### Oficiálny web obce
- Skript: [official_site_monitor.py](official_site_monitor.py)
- Allow-list sekcií: [config/official_site_monitor.json](config/official_site_monitor.json)
- Register: [state/official_site_seen.json](state/official_site_seen.json)
- Posledný report: [state/official_site_latest.json](state/official_site_latest.json)
- História zmien: [state/official_site_history.jsonl](state/official_site_history.jsonl)
- Jednotlivé JSON záznamy: [data/official_site/items/](data/official_site/items/)
- Architektúra: [docs/official-site-monitoring-architecture.md](docs/official-site-monitoring-architecture.md)
- Schéma: [schemas/official_site_document.schema.json](schemas/official_site_document.schema.json)

Originálne prílohy sa hromadne nearchivujú. Ukladá sa URL, metadáta a text iba pri relevantných dokumentoch, ak sa ho podarí spoľahlivo extrahovať. HTTP 429 a neúplné behy nesmú posúvať baseline.

### Historický archív zasadnutí OZ 2026
- Originálne PDF: [data/council_2026_pdfs_2026.zip](data/council_2026_pdfs_2026.zip)
- Extrahovaný text: [data/council_2026_text.json](data/council_2026_text.json)
- Manifest a kontrolné súčty: [data/council_2026_seed.json](data/council_2026_seed.json)

## Technické prostredie

- Cloudové workflowy používajú GitHub-hosted runner `ubuntu-24.04` alebo `ubuntu-latest`.
- Workflowy ŽSK a obecného webu, ktoré potrebujú domácu sieť, používajú self-hosted runner na H96 Max X3 s labelmi `self-hosted, linux, ARM64, h96-home`.
- Presný operačný systém H96 sa v tejto dokumentácii zámerne neuvádza; dôležitý je overený runner a jeho labely.
- Závislosti sú definované priamo v jednotlivých workflowoch. Odstránený bol starý všeobecný `requirements.txt`, ktorý používali iba vyradené jednorazové workflowy.

## Zásady a bezpečnosť

1. Nové položky identifikovať stabilným ID alebo kanonickou URL.
2. Pri neúplnom behu, rate limite alebo chybe zdroja neposúvať baseline.
3. Rozlišovať medzi „nič nové“ a „zdroj sa nepodarilo skontrolovať“.
4. Uchovávať odkazy na originály; originálne súbory ukladať iba pri zdôvodnenej výnimke.
5. hCaptcha ani iné ochrany zdrojov neobchádzať.
6. Do repozitára nevkladať tokeny, heslá ani API kľúče; pred uložením diagnostických výstupov kontrolovať citlivé reťazce.

## Oddelenie projektov

Tento repozitár je samostatný monitorovací a archivačný projekt. Ranný prehľad Lietavská Lúčka beží samostatne v ChatGPT; tento repozitár nie je jeho Apps Script backendom. Projekt je oddelený od repozitára `ranna-uloha-data`.
