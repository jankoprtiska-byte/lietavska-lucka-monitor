# Monitoring Lietavská Lúčka a ŽSK

Samostatný projekt na automatické sledovanie nových oznamov, úradnej tabule a dokumentov obce Lietavská Lúčka a relevantných príspevkov Žilinského samosprávneho kraja o cementárni v Lietavskej Lúčke.

## Stav projektu

Zatiaľ ide o prípravnú a diagnostickú fázu. Automatické denné spúšťanie ani vytvorenie východiskového stavu (baseline) nie sú zapnuté.

## Zásady monitorovania

- Pri obecnom portáli kontrolovať všetky položky v sledovaných sekciách a všetky dostupné prílohy.
- Spracovať celý obsah viacstranových PDF vrátane skenovaných strán pomocou OCR.
- Pri chybe sťahovania alebo OCR označiť položku ako nespracovanú a zachovať jej odkaz.
- Východiskový stav vytvoriť až po úspešnom úplnom diagnostickom spracovaní.
- Pri neúplnom behu nikdy neposúvať východiskový stav.
- Tento repozitár je oddelený od projektu `ranna-uloha-data` a nesmie meniť jeho súbory.

## Sledované zdroje

- Obecné novinky: https://lietavskalucka.esmao.sk/cms/novinky
- Úradná tabuľa: https://lietavskalucka.esmao.sk/edem/uradna-tabula/zoznam
- Žilinský samosprávny kraj: https://zilinskazupa.sk/

## Ďalší krok

Najprv manuálna diagnostika dostupnosti stránok a získavania odkazov na prílohy. Denný plánovač a OCR sa doplnia až po overení diagnostiky a odsúhlasení riešenia.