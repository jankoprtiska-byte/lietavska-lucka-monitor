# Monitoring Lietavská Lúčka a ŽSK

Projekt na automatické sledovanie nových oznamov, úradných dokumentov a relevantných informácií o Lietavskej Lúčke, najmä v súvislosti s plánovanou cementárňou a kvalitou ovzdušia.

## Aktuálny stav

Projekt už nie je iba v diagnostickej fáze. Sú nasadené dva samostatné denné monitory:

- **eSMAO – obecné novinky a úradná tabuľa:** denný prírastkový monitoring beží na cloudovom GitHub Actions runneri.
- **Žilinský samosprávny kraj (ŽSK):** denný RSS monitoring beží na domácom H96 Max X3 so self-hosted GitHub Actions runnerom.

Oba monitory ukladajú stav a posledné výsledky do repozitára. Prvý úspešný beh ŽSK monitora vytvoril východiskový zoznam 63 unikátnych článkov. Prvý potvrdený úspešný beh eSMAO monitora skontroloval 9 aktualít a 197 položiek úradnej tabule bez chýb a bez nových položiek.

Výsledok ŽSK RSS monitoringu je integrovaný do existujúcej rannej úlohy ChatGPT. Prvé reálne ranné načítanie tejto integrácie ešte treba overiť. Integrácia eSMAO reportu do rannej úlohy zatiaľ nie je potvrdená.

Podrobný technický stav, výsledky auditov, obmedzenia a pracovný plán sú v dokumente [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Sledované zdroje

- [eSMAO – Novinky](https://lietavskalucka.esmao.sk/cms/novinky/zoznam?CompanyOwnerID=1323)
- [eSMAO – Úradná tabuľa](https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam)
- [Oficiálny web obce Lietavská Lúčka](https://lietavskalucka.sk/)
- [Žilinský samosprávny kraj](https://zilinskazupa.sk/)
- RSS kanály ŽSK a verejné archívne zdroje podľa dostupnosti

Oficiálny web obce je pokrytý iba čiastočne: viaceré stránky a dokumenty blokuje hCaptcha. RSS monitoring ŽSK takisto nepokrýva všetky PDF, uznesenia a zápisnice, preto zostáva dôležitá aj doplnková kontrola oficiálneho webu.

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
- Register spracovaných článkov: [state/zsk_rss_seen.json](state/zsk_rss_seen.json)

Monitor kontroluje 10 RSS adries, deduplikuje články a porovnáva ich s trvalým registrom už spracovaných položiek.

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
- Odkaz, stiahnutý dokument a kompletne spracovaný text sú tri odlišné stavy.
- Pri PDF evidovať úspešnosť stiahnutia, extrakcie textu a prípadného OCR.
- hCaptcha neobchádzať; blokované zdroje označiť ako nedostupné a hľadať povolené alternatívne zdroje.
- Do repozitára nikdy nevkladať API kľúče, tokeny, heslá ani iné tajomstvá.

## Diagnostika ŽSK z domáceho runnera

Dňa 18. 12. 2026 sa z H96 runnera úspešne otestoval prístup na web ŽSK. RSS kanály a WordPress sitemap boli dostupné; WordPress REST API vracalo 404 a HTML odpovede obsahovali reCAPTCHA.

Podrobnosti sú v [diagnostickom zázname](diagnostics/ZSK_H96_ACCESS_2026-12-18.md). Samostatná [analýza RSS](diagnostics/ZSK_RSS_ANALYSIS_2026-12-18.md) zdokumentovala 16 testovaných URL variantov, 14 úspešných feedov a 63 unikátnych položiek.

## Dôležité obmedzenia a otvorené úlohy

- Obsah oficiálneho webu obce nie je kompletne pokrytý pre prekážky hCaptcha.
- Archív dokumentov zasadnutí obecného zastupiteľstva za rok 2026 nie je kompletný; priame sťahovanie viacerých PDF blokovalo bezpečnostné overenie.
- Pri eSMAO zostáva otvorený technický nesúlad medzi názvom očakávaného baseline súboru v `monitor_esmao.py` a uloženým gzip+Base64 súborom. Aktuálny register funguje, ale záložný postup obnovy treba opraviť a otestovať.
- Treba overiť prvé reálne ranné načítanie ŽSK reportu v ChatGPT a rozhodnúť o integrácii eSMAO reportu.

Aktuálne úlohy a podrobnosti sú vedené v [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Oddelenie projektov

Tento repozitár je samostatný monitorovací a archivačný projekt. Samotná ranná úloha „Ranný prehľad – Lietavská Lúčka“ beží v ChatGPT; tento repozitár nie je jej backendom. Projekt je oddelený od repozitára `ranna-uloha-data` a nesmie meniť jeho súbory.
