# Monitoring Lietavská Lúčka a ŽSK

Repozitár na prírastkové sledovanie obecných oznamov, úradných dokumentov a relevantných informácií Žilinského samosprávneho kraja (ŽSK), najmä v súvislosti s cementárňou a kvalitou ovzdušia v Lietavskej Lúčke.

## Aktuálny stav

- **eSMAO:** denný monitor je naplánovaný na 03:30 UTC na cloudovom GitHub Actions runneri.
- **ŽSK RSS:** denný beh spúšťa lokálny systemd timer na H96 o 04:30 (Europe/Bratislava); výsledok sa kontroluje a pri chybe sa opakuje.
- **Oficiálny web obce:** JSON-first monitor má aktívny baseline; lokálny systemd timer na H96 ho spúšťa o 03:30 (Europe/Bratislava). Pri zmenách textu stránok vytvára presné rozdiely pred/po.
- **Analýza zmien:** obec, ŽSK RSS a eSMAO používajú spoločný `change_diff.py`. Nové a zmenené texty sa ukladajú do `state/change_analysis_pending.json` ako podklady na interpretáciu ChatGPT. Samotné automatické volanie ChatGPT/API zatiaľ nie je nakonfigurované.
- **H96:** pripravený je zberač metrík každých 5 minút, hodinový export histórie, statický dashboard a cloudový watchdog s GitHub Issue upozornením. Read-only probe už úspešne overil CPU/DDR teploty, Ethernet, RAM, disk a stav runnera. Trvalý zberač ešte treba nainštalovať cez root SSH. GitHub Pages zatiaľ nie je aktivované; po nastavení Settings → Pages → Source: GitHub Actions sa dashboard automaticky publikuje.

Podrobný stav, známe obmedzenia a história zmien sú v [PROJECT_STATUS.md](PROJECT_STATUS.md). Praktické informácie o spúšťaní a súboroch sú v [prevádzkovej dokumentácii](docs/repository-operations.md).

## Aktívne GitHub Actions workflowy

| Workflow | Spúšťanie | Účel |
|---|---|---|
| eSMAO daily monitor | denne 03:30 UTC, manuálne a pri zmene kódu/baseline | Nové aktuality a položky úradnej tabule |
| ŽSK RSS monitor | H96 systemd timer 04:30 Europe/Bratislava, manuálne, pri zmene skriptu | Deduplikácia 10 RSS feedov a tematické zmeny |
| Official website JSON monitor | H96 systemd timer 03:30 Europe/Bratislava, manuálne a pri zmene kódu/konfigurácie | Zber prioritných sekcií a porovnanie s baseline |
| H96 hardware capability probe | pri zmene probe/workflow, manuálne | Read-only diagnostika možností H96; nie je to trvalý monitor |
| H96 telemetry archive | každú hodinu o HH:05 UTC, manuálne | Archivácia hodinových vzoriek teploty, CPU, RAM, disku a siete |
| H96 dashboard and outage watchdog | každých 15 minút, manuálne a pri zmene dashboardu | Kontrola dostupnosti H96 a incidentné upozornenia; publikovanie cez GitHub Pages po aktivácii |
| Official website H96 access probe | manuálne a pri zmene diagnostického skriptu | Read-only diagnostika prístupu na obecný web |
| Council 2026 archive | manuálne a pri zmene archivačného skriptu | Stiahnutie PDF cez H96 a extrakcia textu v cloude |
| eSMAO news archive audit | manuálne a pri zmene archivačného skriptu | Obnova historického inventára aktualít |
| Council H96 access probe | manuálne | Diagnostika prístupu k archívu zasadnutí |

## H96 – monitoring

Architektúra a inštalačné pokyny sú v [dokumentácii monitorovania H96](docs/h96-monitoring-architecture.md). Zberač: [h96_monitor.py](h96_monitor.py); inštalátor: [scripts/install_h96_monitor.sh](scripts/install_h96_monitor.sh); hodinový archív: [scripts/archive_h96_metrics.py](scripts/archive_h96_metrics.py); dashboard: [site/h96/index.html](site/h96/index.html). Nasadenie na samotnom boxe a publikovanie GitHub Pages ešte čaká na overenie.

## Hlavné dátové výstupy

- eSMAO: data/monitor/
- ŽSK RSS + PDF/OCR: state/zsk_rss_*.json/md (vrátane state/zsk_rss_documents.json – texty a metadáta PDF)
- Oficiálny web obce: state/official_site_* a data/official_site/items/
- Fronta podkladov na interpretáciu zmien: state/change_analysis_pending.json
- Porovnávanie textov: change_diff.py
- Archív zasadnutí OZ 2026: data/council_2026_pdfs_2026.zip, data/council_2026_text.json, data/council_2026_seed.json

## Technické prostredie

- Cloudové workflowy používajú GitHub-hosted runner ubuntu-24.04 alebo ubuntu-latest.
- Workflowy ŽSK a obecného webu používajú self-hosted runner na H96 Max X3 s labelmi self-hosted, linux, ARM64, h96-home.
- H96 používa samostatný Debian 13 na USB; Android/eMMC zostáva nedotknuté. Runner služba beží pod používateľom github-runner.
- Závislosti sú definované priamo v jednotlivých workflowoch.
- Zdieľaná OCR záloha: `ocr_fallback.py` (Tesseract 5 + slovenčina `slk`, s angličtinou `eng`). Obecný monitor a eSMAO používajú OCR až po neúspechu alebo nízkej kvalite natívnej extrakcie; archív zasadnutí OZ používa RapidOCR a Tesseract ako druhú zálohu.
- H96 runner pripravuje Tesseract do používateľského adresára cez `scripts/bootstrap_tesseract.sh` bez sudo a bez zmeny systémového Debianu; cloudové workflowy inštalujú Tesseract cez apt.

## Zásady a bezpečnosť

1. Pri neúplnom behu alebo chybe zdroja neposúvať baseline.
2. Rozlišovať medzi „nič nové“ a „zdroj sa nepodarilo skontrolovať“.
3. Do repozitára nevkladať tokeny, heslá ani API kľúče.
4. Verejný H96 dashboard nesmie obsahovať interné IP adresy, MAC adresy ani tajné údaje.
5. H96 monitoruje iba sieťové počítadlá; nesleduje obsah komunikácie.

## Oddelenie projektov

Tento repozitár je samostatný monitorovací a archivačný projekt. Ranný prehľad Lietavská Lúčka beží samostatne v ChatGPT; tento repozitár nie je jeho Apps Script backendom. Projekt je oddelený od repozitára ranna-uloha-data.
