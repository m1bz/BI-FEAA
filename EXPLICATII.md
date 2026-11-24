# Explicația proiectului, pe înțelesul tuturor

Documentul acesta te ajută să prezinți aplicația cuiva. Ideea principală este simplă: avem date despre rezervări auto, le organizăm într-o bază locală și le afișăm în grafice și tabele, ca să fie mai ușor de înțeles și comparat.

## Pe scurt, ce face aplicația

Aplicația răspunde la întrebări precum: ce categorii sunt rezervate mai des, ce venituri și costuri sunt înregistrate, ce categorii aleg diferite grupuri de clienți, cum ar putea evolua veniturile și ce ar însemna o schimbare de preț.

Este un **dashboard de analiză**, nu un site pentru rezervarea mașinilor.

## Stack-ul tehnic

- **Python** — limbajul folosit pentru logica aplicației.
- **Streamlit** — construiește interfața web: pagini, meniuri, filtre, tabele și controale.
- **SQLite** — baza de date locală, stocată în `data/carrental.db`; nu cere un server separat.
- **pandas** — organizează rezultatele interogărilor și calculează totaluri și procente.
- **Plotly** — creează grafice interactive.
- **streamlit-plotly-events2** — transmite aplicației click-urile făcute pe pie chart, astfel încât o felie să poată deschide detaliile categoriei.
- **NumPy** — generează date demografice sintetice, repetabil, folosind seed-ul 42.

## Cum circulă datele

1. Fișierul SQL original conține tabelele și datele companiei de închirieri.
2. `build_db.py` transformă dump-ul PostgreSQL pentru SQLite și creează `data/carrental.db`.
3. `generate_demographics.py` adaugă, în tabele separate, venit, educație și stare civilă generate pentru clienții existenți.
4. `models.py` definește view-urile SQL de analiză și interogările comune folosite de dashboard.
5. `urls.py` leagă etichetele din meniu de view-urile fiecărei pagini.
6. `views/` afișează paginile separat; `serializers.py` pregătește tabelele calculate.
7. `app.py` pornește interfața și afișează pagina selectată.

Fișierele principale sunt `app.py` (punctul de pornire), `urls.py` (registrul paginilor), `models.py` (accesul la date), `serializers.py` (tabele pregătite pentru afișare), `views/` (paginile dashboard-ului), `build_db.py` (construirea bazei), `generate_demographics.py` (demografiile sintetice), `requirements.txt` (bibliotecile), `data/carrental.db` (baza gata de folosit) și dump-ul SQL din `data/` (sursa pentru reconstruire). `db.py` păstrează importurile vechi către accesul la date. README-ul conține comenzile de instalare și pornire.

## Recorded payments și Estimated

Selectorul **Recorded | Estimated** se află în sidebar și se aplică tuturor paginilor care folosesc venit.

### Recorded payments

Adună sumele găsite efectiv în `payments.amount`, grupate după rezervare. În setul de date există plăți pentru aproximativ 35.000 din 100.000 de rezervări; rezervările fără plată înregistrată nu contribuie.

Pe scurt: arată plățile existente în date, dar acoperă doar rezervările cu plăți.

### Estimated

Calculează o valoare pentru fiecare rezervare, chiar dacă nu există o plată:

`tarif zilnic × zile închiriate × (1 − discountul rezervării)`

Durata este diferența dintre preluare și predare, rotunjită în sus la zile întregi, cu minimum o zi. Tariful vine din `rates.daily_rate` și se leagă de categoria mașinii: Economy 39, Compact 45, Midsize 55, SUV 75, Minivan 85, Luxury 129. Setul de date nu precizează moneda acestor tarife.

Pe scurt: este valoarea teoretică a rezervării la tariful din bază, nu dovada că suma a fost facturată sau încasată. Recorded e potrivit pentru analiza plăților observate; Estimated acoperă toate rezervările.

## Cele cinci pagini

### 1. Rental mix

Arată numărul și ponderea rezervărilor pentru fiecare categorie. Poți filtra după an.

- Graficul cu bare compară numărul de rezervări.
- Pie chart-ul arată ponderea categoriilor; fiecare felie are culoarea ei și poate fi apăsată.
- Click pe bară sau felie intră în categoria respectivă și afișează modelele ei. Sidebar-ul marchează categoria selectată.
- **← All categories** revine la lista completă.

### 2. Profitability

Compară venitul, mentenanța, profitul și marja pe categorie și an:

- `profit = venit − cost mentenanță`
- `marjă = profit / venit × 100`

Graficul cu bare grupate pune venitul, costul și profitul unul lângă altul. Mentenanța acoperă toată flota, iar Recorded payments doar rezervările cu plată, de aceea profitul pe baza Recorded este subestimat. Pagina avertizează despre asta.

### 3. Customer profile

Alegi o dimensiune: **Age band**, **Membership**, **Income band**, **Education** sau **Marital status**. Ultimele trei sunt marcate **GENERATED**.

- În starea **All**, fiecare bară reprezintă o grupă, de exemplu `18-29` sau `standard`.
- Bara este împărțită pe categorii auto. Înălțimea totală și fiecare segment arată numere reale de rezervări, nu procente normalizate la 100%.
- Legenda arată categoriile: Economy, Compact, Midsize, SUV, Minivan și Luxury.
- Click pe bară sau alegerea grupei din sidebar restrânge pagina la acel grup. Apar rezervările pe categorie și model și graficul modelelor.
- **← All profile groups** revine la toate grupele.

Vârsta din profil este calculată la 31 decembrie 2025. Rezervările repetate sunt numărate; deci graficul descrie rezervări, nu numărul de clienți unici.

### 4. Revenue forecast

Graficul liniar arată venitul lunar istoric și valorile estimate după ultima lună disponibilă. Poți alege orizontul de 1–24 luni și metoda:

- **Seasonal** repetă valoarea aceleiași luni din anul precedent și o ajustează după raportul dintre ultimele 12 luni și cele 12 luni anterioare.
- **Linear trend** prelungește o linie ajustată pe venitul lunar; nu modelează bine sezonalitatea.
- **Average growth** aplică rata medie de schimbare lunară observată în trecut.

Banda de variație este orientativă și se bazează pe variația lunară istorică; nu garantează venitul viitor.

### 5. Price impact

Pornește de la venitul din 2025 și compară baza cu un scenariu după modificarea prețului. Poți schimba prețul, elasticitatea și categoria.

`venit scenariu = venit de bază × (1 + schimbare preț) × (1 + elasticitate × schimbare preț)`

Elasticitatea este o presupunere aleasă de utilizator, nu este estimată din rezervări. Costurile rămân fixe. Graficul arată consecința formulei, nu o prognoză sigură a comportamentului clienților.

## Tabelele noi pentru clienți

Datele originale nu conțin venit, educație sau stare civilă. Generatorul adaugă aceste informații separat:

- `education_levels` — High school, Bachelor, Master, Doctorate.
- `marital_statuses` — Single, Married, Divorced, Widowed.
- `income_bands` — `<30k`, `30-60k`, `60-100k`, `100k+`, cu limite de venit.
- `customer_demographics` — un rând pentru fiecare client: venit numeric, cheile către cele trei tabele și `is_synthetic=1`.

`v_customer_profile` este un view SQLite, adică o interogare salvată, nu o copie a clienților. Unește clientul, membership-ul și noile valori demografice.

Mai există două view-uri de analiză:

- `v_booking` combină rezervarea cu mașina, modelul, categoria, clientul, durata și ambele versiuni de venit.
- `v_costs` leagă costurile de mentenanță de categoria vehiculului și de dată.

**Aceste valori demografice au fost generate pentru acest proiect și nu sunt prezente în setul original de date despre închirieri auto.** Nu sunt informații reale despre clienți.

## Cum sunt generate demografiile

Scriptul folosește seed-ul fix **42** și procesează clienții în ordine după `customer_id`, deci rerularea reproduce aceleași valori.

- Venitul este nominal în USD, limitat între 20.000 și 250.000. Formula este `(24.000 + 950 × vârsta la 31.12.2025) × multiplicator membership × zgomot lognormal`.
- Multiplicatorii sunt standard 1,00; silver 1,05; gold 1,10; platinum 1,15. Zgomotul are sigma 0,35 și este ajustat astfel încât media multiplicatorului să fie 1.
- Educația este aleasă aleator cu probabilități care variază după percentila venitului și vârstă.
- Starea civilă este aleasă cu probabilități care variază după grupa de vârstă.
- Categoria mașinii și tariful ei nu sunt folosite pentru a genera venitul.

La rerulare, scriptul înlocuiește doar rândurile din `customer_demographics`. Nu schimbă tabelele originale cu clienți, rezervări, vehicule, tarife, plăți sau mentenanță. Apoi verifică numărul de rânduri, valorile lipsă, intervalele de venit, cheile externe și numărul de rânduri din `v_customer_profile`.

Pentru comenzile exacte de instalare, pornire, reconstruire a bazei și publicare pe GitHub, consultă [README.md](README.md).
