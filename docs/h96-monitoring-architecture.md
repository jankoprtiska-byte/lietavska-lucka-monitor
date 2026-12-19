# H96 – návrh monitorovania a prevádzky

## Cieľ

Poskytnúť aktuálny stav H96 Max X3, historické merania a upozornenie pri výpadku. Monitorovanie musí fungovať nezávisle od samotného zariadenia: lokálny proces nemôže oznámiť vlastné vypnutie.

## Implementované komponenty

- h96_health_probe.py: read-only diagnostika zariadenia a runnera.
- h96_monitor.py: nízkozaťažový zberač, každých 5 minút zapisuje JSONL, latest.json a predchádzajúce počítadlá; lokálna retencia 30 dní.
- scripts/install_h96_monitor.sh: root-only inštalátor systemd oneshot služby a 5-minútového timeru. Zberač beží pod používateľom github-runner a zapisuje do /var/lib/h96-monitor.
- scripts/archive_h96_metrics.py a h96-telemetry-archive.yml: export najnovšej vzorky z každého 15-minútového intervalu do data/h96/metrics/; plánovaný beh je každých 15 minút.
- scripts/build_h96_dashboard.py a site/h96/index.html: statický dashboard s dostupnosťou, teplotou, CPU, RAM, diskom a sieťovými počítadlami.
- h96-dashboard-watchdog.yml: cloudová kontrola každých 15 minút. Kontrolný job sa zaradí na H96; cloudová časť zistí, či sa job spustil, a vytvorí/uzavrie incident v GitHub Issues. Nepoužíva runner API endpoint, ktorý vyžaduje administration:read.

## Navrhovaná architektúra

1. **Lokálny zberač na H96** – systemd služba/timer, interval 5 minút. Zapisuje kompaktné JSONL merania a posledný stav.
2. **Prenos histórie** – dávkový export raz za 15 minút, jedna najnovšia vzorka z každého 15-minútového intervalu; nie commit každých 5 minút. Denné JSONL súbory a automatická retencia.
3. **Nezávislý watchdog v GitHub-hosted cloude** – každých 15 minút spustí krátky canary job na H96 a v cloude vyhodnotí jeho stav. Nepotrebuje administračný prístup k runner API. Pri nedostupnosti vytvorí jednu otvorenú incidentnú udalosť; po obnovení ju uzavrie.
4. **Dashboard** – statická webová stránka s aktuálnym stavom, poslednou aktualizáciou, grafmi a zoznamom incidentov. Hosting cez GitHub Pages, ak je pre repozitár dostupný; inak treba zvoliť existujúci verejný hosting.
5. **Upozornenia** – prvá bezpečná verzia cez GitHub Actions failure/issue notifications. Priame push/SMS upozornenie vyžaduje používateľom zvolený kanál a jeho token/konfiguráciu.

## Merané veličiny

- dostupnosť runnera a hosta, posledný heartbeat, uptime a reštarty,
- CPU load a vyťaženie (z rozdielu /proc/stat), teplota zo sysfs thermal zones,
- RAM celkom/dostupná, swap, zaplnenie úložiska,
- sieťové rozhrania, link state, kumulatívne RX/TX bajty a prírastok medzi meraniami,
- stav systemd služby GitHub Actions runnera,
- voliteľne frekvencia CPU a throttling, ak ich zariadenie sprístupní.

Teploty, napájanie a throttling budú zobrazované iba vtedy, ak ich H96 reálne poskytuje v sysfs. Neodvodzujeme ich odhadom.

## Ochrana dát

- žiadne heslá, tokeny, MAC adresy ani interné IP adresy vo verejnom dashboarde,
- nesledovať obsah sieťovej komunikácie; iba počítadlá bajtov,
- uchovávať surové merania lokálne, exportovať jednu vzorku za 15-minútový interval,
- história s retenciou (navrhovane 12 mesiacov), incidenty uchovávať samostatne,
- jeden otvorený incident na jeden výpadok, aby nevznikali opakované upozornenia.

## Nasadenie – aktuálny stav

Kód a workflowy sú uložené v repozitári. Read-only probe úspešne prešiel na H96. Collector, systemd jednotky vytvárané inštalátorom, hodinový archív, dashboard a cloud watchdog sú pripravené, ale trvalá služba ešte nie je nainštalovaná na hoste. Dashboard sa aktualizuje každých 15 minút; aktuálne metriky preberá z posledného záznamu lokálneho 5-minútového zberača a historické grafy z 15-minútového archívu. Publikuje sa cez GitHub Pages. Prvý pokus o deploy (run 50478154509) potvrdil, že Pages zatiaľ nie je v repozitári aktivované; workflow je upravený tak, aby cloudový watchdog pokračoval aj bez Pages. Na zverejnenie treba v Settings → Pages nastaviť Build and deployment → Source: GitHub Actions. Po aktivácii sa dashboard automaticky publikuje pri ďalšom 15-minútovom behu. Upozornenie pri výpadku používa GitHub Issue priradenú vlastníkovi repozitára, aby prišla notifikácia; závisí od GitHub notifikačných nastavení.

Inštalátor sa musí spustiť ako root z checkoutu repozitára. GitHub Actions runner beží ako github-runner; probe potvrdil, že nemá sudo a systemd user lingering je vypnutý. Inštalácia preto vyžaduje existujúce root SSH prihlásenie. Inštalátor nemení OS ani boot konfiguráciu a nevstupuje do Android/eMMC časti zariadenia.

## Prvé overenie

Workflow .github/workflows/h96-health-probe.yml sa spúšťa po zmene diagnostického skriptu alebo manuálne. Výsledný artifact h96-health-capabilities je diagnostika dostupných možností; neobsahuje tajomstvá zámerne.
