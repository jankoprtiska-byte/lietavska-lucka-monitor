# Prevádzková dokumentácia repozitára

Aktualizované: 19. 12. 2026

## Aktívne workflowy

| Súbor workflow | Runner | Spustenie | Účel / výstup |
|---|---|---|---|
| esmao-daily-monitor.yml | ubuntu-24.04 | denne 03:30 UTC + manuálne + zmena kódu/baseline | eSMAO; data/monitor/ |
| zsk-rss-monitor.yml | H96 self-hosted | denne 03:30 UTC + manuálne + zmena skriptu | ŽSK RSS; state/zsk_rss_* |
| official-site-json-monitor.yml | H96 self-hosted | denne 02:30 UTC + manuálne + zmena kódu/konfigurácie | Oficiálny web; state/official_site_* a data/official_site/items/ |
| h96-health-probe.yml | H96 self-hosted | manuálne + zmena probe/workflow | Read-only diagnostika hardvérových a systémových možností H96; Actions artifact |
| official-site-h96-access-probe.yml | H96 self-hosted | manuálne + zmena diagnostiky | Diagnostika prístupu na obecný web |
| council-2026-archive.yml | H96 + cloud | manuálne + zmena archivačného skriptu | Archív PDF a extrahovaný text |
| esmao-news-archive-audit.yml | ubuntu-24.04 | manuálne + zmena skriptu | Historický inventár eSMAO |
| council-h96-access-probe.yml | H96 self-hosted | manuálne | Diagnostika prístupu k archívu OZ |

H96 runner sa vyberá podľa labelov self-hosted, linux, ARM64, h96-home. Runner služba sa spúšťa pod používateľom github-runner. H96 používa Debian 13 z USB; Android/eMMC zostáva nedotknuté.

## H96 – monitorovanie

Pozri docs/h96-monitoring-architecture.md. Aktuálne je nasadený iba read-only probe h96_health_probe.py, ktorý zisťuje dostupné teplotné zóny, RAM, úložisko, sieťové počítadlá, stav runner služby, routovaciu tabuľku, neinteraktívne sudo a systemd linger. Workflow h96-health-probe.yml vytvára artifact h96-health-capabilities.

Probe nemení konfiguráciu zariadenia, neinštaluje službu a nezapisuje trvalú históriu. Pred inštaláciou systemd monitorovacej služby treba vyhodnotiť probe a oprávnenia používateľa. Verejný dashboard a nezávislý watchdog zatiaľ nie sú zapnuté.

## Zásady prevádzky

1. Pred zmenou systému H96 najprv overiť práva a dostupné rozhrania.
2. Nikdy nezverejniť interné IP/MAC adresy, tokeny ani heslá.
3. Zber sieťovej prevádzky obmedziť na počítadlá RX/TX bajtov.
4. História má byť agregovaná a retencovaná; nevytvárať Git commit každých päť minút.
5. Výpadok musí vyhodnocovať nezávislý cloudový watchdog, nie iba proces bežiaci na H96.

## Ostatné monitorovacie procesy

eSMAO používa čitateľný JSON baseline a pred zberom ho validuje. ŽSK a oficiálny web obce používajú vlastné registre v state/. Historické výstupy v data/ a diagnostics/ sa nemažú bez kontroly závislostí.
