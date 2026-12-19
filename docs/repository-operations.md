# Prevádzková dokumentácia repozitára

Aktualizované: 19. 12. 2026

## Aktívne workflowy

| Súbor workflow | Runner | Spustenie | Účel / výstup |
|---|---|---|---|
| esmao-daily-monitor.yml | ubuntu-24.04 | denne 03:30 UTC + manuálne + zmena kódu/baseline | eSMAO; data/monitor/ |
| zsk-rss-monitor.yml | H96 self-hosted | denne 03:30 UTC + manuálne + zmena skriptu | ŽSK RSS; state/zsk_rss_* |
| official-site-json-monitor.yml | H96 self-hosted | denne 02:30 UTC + manuálne + zmena kódu/konfigurácie | Oficiálny web; state/official_site_* a data/official_site/items/ |
| h96-health-probe.yml | H96 self-hosted | manuálne + zmena probe/workflow | Read-only diagnostika hardvérových a systémových možností H96; Actions artifact |
| h96-telemetry-archive.yml | H96 self-hosted | každú hodinu o HH:05 UTC + manuálne | Export hodinových vzoriek z lokálnej histórie do data/h96/metrics/ |
| h96-dashboard-watchdog.yml | cloud ubuntu-24.04 + H96 canary | každých 15 minút + manuálne + zmena dashboardu/workflow | Kontrola dostupnosti, GitHub Issue incidenty a GitHub Pages dashboard |
| official-site-h96-access-probe.yml | H96 self-hosted | manuálne + zmena diagnostiky | Diagnostika prístupu na obecný web |
| council-2026-archive.yml | H96 + cloud | manuálne + zmena archivačného skriptu | Archív PDF a extrahovaný text |
| esmao-news-archive-audit.yml | ubuntu-24.04 | manuálne + zmena skriptu | Historický inventár eSMAO |
| council-h96-access-probe.yml | H96 self-hosted | manuálne | Diagnostika prístupu k archívu OZ |

H96 runner sa vyberá podľa labelov self-hosted, linux, ARM64, h96-home. Runner služba sa spúšťa pod používateľom github-runner. H96 používa Debian 13 z USB; Android/eMMC zostáva nedotknuté.

## H96 – monitorovanie

Pozri docs/h96-monitoring-architecture.md. Read-only probe h96_health_probe.py úspešne overil CPU/DDR teploty, RAM, disk, Ethernet a stav runnera. h96_monitor.py je pripravený na 5-minútový systemd timer; inštalátor scripts/install_h96_monitor.sh musí spustiť root cez SSH. Dáta sa ukladajú do /var/lib/h96-monitor pod používateľom github-runner. scripts/archive_h96_metrics.py a workflow h96-telemetry-archive.yml archivujú jednu vzorku za hodinu do data/h96/metrics/.

Dashboard je v site/h96/index.html. Cloudový watchdog h96-dashboard-watchdog.yml každých 15 minút skúša kontrolný job na H96 a vytvorí/uzavrie incident v GitHub Issues. Publikovanie závisí od aktivácie GitHub Pages (Settings → Pages → Source: GitHub Actions). Zatiaľ nie je potvrdené trvalé nasadenie zberača ani verejnej stránky.

Jednorazová inštalácia zberača (SSH prihlásenie ako root):

```bash
cd /opt/actions-runner/_work/lietavska-lucka-monitor/lietavska-lucka-monitor
git pull --ff-only origin main
bash scripts/install_h96_monitor.sh
```

Inštalátor vytvorí /opt/h96-monitor, /var/lib/h96-monitor a systemd službu/timer. Proces beží ako github-runner; nevyžaduje sudo pre každé meranie. Overenie: systemctl status h96-monitor.timer a systemctl status h96-monitor.service.

## Zásady prevádzky

1. Pred zmenou systému H96 najprv overiť práva a dostupné rozhrania.
2. Nikdy nezverejniť interné IP/MAC adresy, tokeny ani heslá.
3. Zber sieťovej prevádzky obmedziť na počítadlá RX/TX bajtov.
4. História má byť agregovaná a retencovaná; nevytvárať Git commit každých päť minút.
5. Výpadok musí vyhodnocovať nezávislý cloudový watchdog, nie iba proces bežiaci na H96.

## Ostatné monitorovacie procesy

eSMAO používa čitateľný JSON baseline a pred zberom ho validuje. ŽSK a oficiálny web obce používajú vlastné registre v state/. Historické výstupy v data/ a diagnostics/ sa nemažú bez kontroly závislostí.
