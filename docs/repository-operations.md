# Prevádzková dokumentácia repozitára

Aktualizované: 19. 12. 2026

Tento dokument je praktickým zoznamom aktívnych spúšťacích mechanizmov, ich závislostí a miest, kam zapisujú výsledky. Historické diagnostické výstupy zostávajú v `data/` a `diagnostics/`; ich pôvodné jednorazové skripty sa už neudržiavajú.

## Aktívne workflowy

| Súbor workflow | Runner | Spustenie | Skript / vstup | Výstup |
|---|---|---|---|---|
| `esmao-daily-monitor.yml` | `ubuntu-24.04` | denne 03:30 UTC + manuálne + zmena kódu/baseline | `monitor_esmao.py`, `municipality_crawl.py` | `data/monitor/` |
| `zsk-rss-monitor.yml` | H96 self-hosted | denne 03:30 UTC + manuálne + zmena skriptu | `zsk_rss_monitor.py` | `state/zsk_rss_*.json/md` |
| `official-site-json-monitor.yml` | H96 self-hosted | denne 02:30 UTC (03:30 zimný / 04:30 letný čas) + manuálne + zmena kódu/konfigurácie | `official_site_monitor.py`, `config/official_site_monitor.json` | `state/official_site_*`, `data/official_site/items/` |
| `official-site-h96-access-probe.yml` | H96 self-hosted | manuálne + zmena diagnostického skriptu | `official_site_h96_access_probe.py`, `official_site_h96_full_audit.py` | Actions artifact |
| `council-2026-archive.yml` | H96 + cloud | manuálne + zmena archivačného skriptu | `council_h96_pdf_archive.py`, `council_2026_archive.py` | ZIP, JSON text a manifest v `data/` |
| `esmao-news-archive-audit.yml` | `ubuntu-24.04` | manuálne + zmena skriptu | `esmao_news_archive_audit.py` | `data/esmao_news_archive_inventory_2026.json` |
| `council-h96-access-probe.yml` | H96 self-hosted | manuálne | `council_h96_access_probe.py` | Actions artifact |

H96 runner sa vyberá výhradne podľa labelov `self-hosted, linux, ARM64, h96-home`. Táto dokumentácia nepredpokladá konkrétnu distribúciu operačného systému.

## Dôležité závislosti

### eSMAO

`monitor_esmao.py` importuje z `municipality_crawl.py` tieto spoločné funkcie a konštanty:

- `LISTINGS`
- `crawl_listing`
- `crawl_detail`

Preto sa `municipality_crawl.py` nesmie odstrániť ako nepoužívaný experiment. Je to runtime závislosť denného eSMAO monitora. Staré moduly `municipality_documents.py` a `municipality_ocr.py` patrili k vyradenému jednorazovému auditu príloh a už nie sú súčasťou denného behu.

eSMAO baseline:
- `data/esmao_noticeboard_baseline_2026-12-17.json`: 197 položiek úradnej tabule, každá s platnou URL.
- `data/esmao_news_archive_inventory_2026.json`: 113 položiek historických aktualít.

Monitor používa čitateľný JSON baseline. Duplicitná gzip+Base64 verzia bola odstránená, pretože jej tvar záznamov nezodpovedal validátoru denného monitora. Pred spustením monitorovania workflow vykoná:

```bash
python monitor_esmao.py --check-baselines
```

Ak kontrola zlyhá, samotný crawler sa nespustí.

### ŽSK

`zsk_rss_monitor.py` používa `requests` a beží na H96. Po úspešnom načítaní feedov zapisuje deduplikačný register, posledný report a tematický katalóg. Pri neúspešnom alebo neúplnom behu sa stav nesmie posunúť.

### Oficiálny web obce

`official_site_monitor.py` používa konfiguračný allow-list a PyMuPDF pre extrakciu PDF. Workflow má denný schedule `30 2 * * *` (02:30 UTC), manuálne spúšťanie a push spúšťanie pri zmene monitorovacieho kódu alebo konfigurácie. V slovenskom čase je to 03:30 počas zimného času a 04:30 počas letného času. Čas UTC je zámerný, aby kontrola prebehla pred ranným prehľadom a približne hodinu pred denným ŽSK RSS behom o 03:30 UTC. Pri plnom úspešnom behu zapisuje baseline a JSON záznamy. Pri rate limite alebo neúplnom zbere sa baseline nesmie posunúť.

## Dátové adresáre

| Cesta | Obsah | Pravidlo |
|---|---|---|
| `data/monitor/` | eSMAO register, posledný report, história | Aktívne generované dáta |
| `state/` | baseline a posledné reporty obecných a ŽSK monitorov | Aktívne stavové dáta |
| `data/official_site/items/` | JSON záznamy jednotlivých položiek oficiálneho webu | Zachovať text a metadáta |
| `data/council_2026_pdfs_2026.zip` | historické originálne PDF zasadnutí OZ | Zachovať |
| `data/council_2026_text.json` | úplný extrahovaný text zasadnutí OZ | Zachovať |
| `data/*2026-12-17*.json` | historické inventáre a diagnostické výsledky | Zachovať ako dôkaz a reprodukovateľný záznam |
| `diagnostics/` | vybrané diagnostické reporty | Zachovať; dočasné Actions artifacts nie sú náhradou trvalých dát |

## Odstránené časti

Pri upratovaní 19. 12. 2026 boli odstránené dokončené jednorazové workflowy a ich samostatné skripty: mapovanie a audit archívu OZ, jednorazový import baseline eSMAO, starý kompletný zber príloh obce, všeobecný portálový test, audit zrkadiel Pravenec/Tužina, experimentálne Wayback audity/extrakcie a jednorazové diagnostiky ŽSK RSS. Odstránené boli aj samostatné experimentálne probe/test skripty bez väzby na aktívne workflowy.

Užitočné dátové výsledky sa nevymazali. Zachovali sa JSON/Markdown reporty, historické inventáre, textové extrakcie, archív PDF, manifesty a baseline registre. Počas kontroly závislostí bol obnovený `municipality_crawl.py`, pretože ho denný eSMAO monitor importuje.

## Pravidlá budúceho upratovania

1. Pred odstránením skriptu vyhľadať jeho importy a odkazy vo všetkých workflowoch.
2. Pred odstránením workflowu overiť, či nie je jediným spôsobom obnovy alebo aktualizácie dôležitého archívu.
3. Výstupy, ktoré majú historickú hodnotu, ponechať aj po odstránení generujúceho skriptu.
4. Neodstraňovať súbory v `state/` ani `data/official_site/items/` bez samostatnej kontroly nadväzujúcich registrov.
5. Po každom čistení overiť YAML workflowov, cesty k skriptom, importy a posledné výsledky behov.
6. V README uvádzať iba aktívne procesy; podrobnú históriu ponechať v `PROJECT_STATUS.md`.
