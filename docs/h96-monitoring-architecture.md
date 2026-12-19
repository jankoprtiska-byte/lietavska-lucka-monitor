# H96 – návrh monitorovania a prevádzky

## Cieľ

Poskytnúť aktuálny stav H96 Max X3, historické merania a upozornenie pri výpadku. Monitorovanie musí fungovať nezávisle od samotného zariadenia: lokálny proces nemôže oznámiť vlastné vypnutie.

## Navrhovaná architektúra

1. **Lokálny zberač na H96** – systemd služba/timer, interval 5 minút. Zapisuje kompaktné JSONL merania a posledný stav.
2. **Prenos histórie** – dávkový export (najviac raz za hodinu) do dátového úložiska; nie commit každých 5 minút. Denné JSONL súbory a automatická retencia.
3. **Nezávislý watchdog v GitHub-hosted cloude** – kontroluje dostupnosť self-hosted runnera cez GitHub API a čas posledného úspešného merania. Pri výpadku vytvorí jednu otvorenú incidentnú udalosť; po obnovení ju uzavrie alebo pridá záznam o obnovení.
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
- uchovávať surové merania lokálne, exportovať agregované hodinové vzorky,
- história s retenciou (navrhovane 12 mesiacov), incidenty uchovávať samostatne,
- jeden otvorený incident na jeden výpadok, aby nevznikali opakované upozornenia.

## Nasadenie – aktuálny stav

Zatiaľ je pridaný iba read-only diagnostický probe workflow. Jeho výstup overí dostupné senzory, práva runner používateľa, systemd a sieťové rozhrania. Trvalú službu ani verejný dashboard nemožno bezpečne zapnúť pred týmto overením a kontrolou spôsobu publikovania GitHub Pages.

## Prvé overenie

Workflow .github/workflows/h96-health-probe.yml sa spúšťa po zmene diagnostického skriptu alebo manuálne. Výsledný artifact h96-health-capabilities je diagnostika dostupných možností; neobsahuje tajomstvá zámerne.
