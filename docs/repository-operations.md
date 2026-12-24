# Prevádzková dokumentácia repozitára

Aktualizované: 19. 12. 2026

## Aktívne workflowy

| Súbor workflow | Runner | Spustenie | Účel / výstup |
|---|---|---|---|
| esmao-daily-monitor.yml | ubuntu-24.04 | denne 03:30 UTC + manuálne + zmena kódu/baseline | eSMAO; data/monitor/ |
| zsk-rss-monitor.yml | H96 self-hosted | H96 systemd timer 04:30 Europe/Bratislava + manuálne + zmena skriptu | ŽSK RSS; state/zsk_rss_* |
| official-site-json-monitor.yml | H96 self-hosted | H96 systemd timer 03:30 Europe/Bratislava + manuálne + zmena kódu/konfigurácie | Oficiálny web; state/official_site_* a data/official_site/items/ |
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

## Denné spúšťanie obce a ŽSK z H96\n\nGitHub `schedule` bol odstránený z oboch workflowov, pretože GitHub plánovač spúšťal behy s veľkým oneskorením. Časovanie teraz riadi lokálny systemd na H96:\n\n- `official-site-monitor.timer`: denne 03:30 Europe/Bratislava.\n- `zsk-rss-monitor.timer`: denne 04:30 Europe/Bratislava.\n- Príslušné `.service` jednotky spúšťajú `scripts/h96-dispatch-monitor.sh`, ktorý cez GitHub CLI vyvolá `workflow_dispatch`, čaká na konkrétny beh, overuje jeho výsledok a pri chybe/timeout opakuje celý beh najviac 3-krát.\n- Pre obecný monitor je timeout jedného pokusu 40 minút; pre ŽSK 20 minút.\n- `Persistent=true` zabezpečí dobehnutie zmeškaného timeru po štarte H96.\n\nInštalácia (root SSH na H96, po nastavení autentifikácie GitHub CLI pre používateľa `github-runner`):\n\n```bash\ncd /opt/actions-runner/_work/lietavska-lucka-monitor/lietavska-lucka-monitor\ngit pull --ff-only origin main\nbash scripts/install_h96_job_timers.sh\n```\n\nGitHub CLI musí byť nainštalované a prihlásené pod používateľom `github-runner` s oprávnením Actions: write pre tento repozitár. Overenie: `sudo -u github-runner -H gh auth status`. Token sa nesmie ukladať do repozitára ani posielať v chate. Stav timerov: `systemctl list-timers official-site-monitor.timer zsk-rss-monitor.timer`; logy: `journalctl -u official-site-monitor.service -u zsk-rss-monitor.service`.\n\n## Porovnávanie textov a príprava na interpretáciu ChatGPT

- Spoločná knižnica `change_diff.py` normalizuje text a vytvára deterministický unified diff s presnými pridanými/odstránenými pasážami.
- Obecný web: pri zmene SHA stránky sa načíta predchádzajúci text z `data/official_site/items/<item_id>.json` a aktuálny text; rozdiel sa uloží do spoločnej fronty.
- ŽSK: RSS položky sa priebežne ukladajú v `state/zsk_rss_seen.json` ako textové snapshoty. Pri zmene titulku/popisu/obsahu vznikne diff; nové články sa tiež pripravia na analýzu.
- eSMAO: monitor načíta detaily známych položiek a porovná ich textové snapshoty v `data/monitor/item_snapshots.json`; nové a zmenené položky sa pripravia na analýzu.
- Spoločná fronta `state/change_analysis_pending.json` obsahuje zdroj, názov, URL, predchádzajúci/aktuálny text, diff a stav `pending_chatgpt`. Je to vstupný dátový kontrakt pre rannú úlohu.
- Python iba zisťuje presný rozdiel. Interpretáciu významu, dopadov, termínov a dôležitosti má vykonať ChatGPT. Automatické volanie modelu z GitHub Actions nie je zapojené; fronta sa musí načítať do rannej úlohy.
- Pri neúplnom zbere sa baseline/snapshot neposúva. Pri prvom vytvorení snapshotu sa existujúce záznamy potichu nastavia ako východiskový stav.

## Zásady prevádzky

1. Pred zmenou systému H96 najprv overiť práva a dostupné rozhrania.
2. Nikdy nezverejniť interné IP/MAC adresy, tokeny ani heslá.
3. Zber sieťovej prevádzky obmedziť na počítadlá RX/TX bajtov.
4. História má byť agregovaná a retencovaná; nevytvárať Git commit každých päť minút.
5. Výpadok musí vyhodnocovať nezávislý cloudový watchdog, nie iba proces bežiaci na H96.

## Ostatné monitorovacie procesy

eSMAO používa čitateľný JSON baseline a pred zberom ho validuje. ŽSK a oficiálny web obce používajú vlastné registre v state/. Historické výstupy v data/ a diagnostics/ sa nemažú bez kontroly závislostí.
