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

Fișierele principale sunt `manage.py` (pornirea serverului), `app.py` (punctul de pornire al interfeței), `urls.py` (registrul paginilor), `models.py` (accesul la date), `serializers.py` (tabele pregătite pentru afișare), `forecasting.py` (metodele prognozei), `exporters.py` (importuri de compatibilitate pentru Excel și HTML), `views/` (paginile dashboard-ului), `build_db.py` (construirea bazei), `generate_demographics.py` (demografiile sintetice), `requirements.txt` (bibliotecile), `data/carrental.db` (baza gata de folosit) și dump-ul SQL din `data/` (sursa pentru reconstruire). `db.py` păstrează importurile vechi către accesul la date. README-ul conține comenzile de instalare și pornire, iar `PRESENTATION.md` oferă un ghid scurt pentru prezentarea proiectului.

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

## Paginile dashboard-ului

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

## Exporturi pentru Tema 2

Pagina **Exports** folosește un formular pentru filtrele de date, locație și categorie. Secțiunile pentru scor, prognoză și hartă au controale independente: se actualizează doar secțiunea modificată. Datele filtrate sunt păstrate în cache. Fișierele Excel și HTML se pregătesc separat, la apăsarea butonului dedicat, apoi se descarcă fără reconstruirea analizei.

Codul interfeței se află în `frontend/exports.py`, graficele geografice în `frontend/maps.py`, șablonul HTML în `frontend/templates/map.html`, iar stilul sidebar-ului în `frontend/assets/sidebar.css`. `services/exports.py` pregătește datele și calculele; `services/workbook.py` scrie Excel-ul. `views/exports.py` conectează pagina la meniu.

Excel-ul include foi descriptive, scoruri pe state, prognoza, setările și grafice editabile. Detaliile individuale ale rezervărilor sunt opționale. Mediile împart venitul la toate rezervările filtrate; lipsa unei plăți rămâne o celulă goală în detalii. Procentele au valori și formate procentuale Excel reale. Prognoza exportată exclude lunile parțiale de la limitele intervalului și consideră zero lunile complete fără rezervări. Scorul compară relativ statele selectate și nu măsoară profitabilitatea. Pragurile controlează culorile din Excel.

HTML-ul include o singură hartă pe state, cu markere opționale activate prin checkbox, și structura plăților. Biblioteca Plotly este inclusă în fișier, dar contururile geografice pot necesita acces la resursele Plotly. Markerele folosesc centre aproximative ale statelor, deoarece datele nu conțin coordonate ale filialelor.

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

## Unde se află fiecare funcționalitate în cod

Tabelul este un index pentru prezentare și modificări. Fiecare link duce la fișierul și funcția care implementează funcționalitatea; pe GitHub include și linia din versiunea curentă. Numele funcției rămâne reperul util dacă liniile se deplasează ulterior.

| Funcționalitate | Fișier și funcție | Ce face codul |
| --- | --- | --- |
| Pornirea serverului | [manage.py → main()](manage.py#L11) | Lansează `python -m streamlit run app.py` cu interpretul activ; acceptă și aliasul `runserver`. |
| Titlu, sidebar și baza venitului | [app.py → main()](app.py#L12) | Configurează pagina; selectorul Recorded/Estimated stabilește `revenue_col` transmis paginilor. |
| Navigarea între pagini | [urls.py → render_page()](urls.py#L21) | Dicționarul `PAGES` asociază fiecare etichetă cu `render()` al paginii. |
| Crearea view-urilor SQLite | [models.py → ensure_views()](models.py#L63) | Verifică existența și coloanele view-urilor; le creează când lipsesc ori au schema veche. |
| Citirea datelor și cache SQL | [models.py → query()](models.py#L93) | Execută SQL parametrizat și returnează un DataFrame; `version` poate invalida cache-ul când baza se schimbă. |
| Numărul și ponderea rezervărilor | [views/rental_mix.py → render()](views/rental_mix.py#L10) | SQL `COUNT(*)` și `share_pct`; grupează pe categorie sau model și aplică filtrul de an. |
| Selectarea categoriei prin grafic | [views/common.py → sync_rental_category()](views/common.py#L25) | Copiază selecția barei în filtrul categoriei. Click-ul pe pie este tratat în `views/rental_mix.py → render()`. |
| Revenirea la toate categoriile | [views/common.py → clear_rental_category()](views/common.py#L39) | Resetează categoria și versiunile widgeturilor din session state. |
| Interfața de profitabilitate | [views/profitability.py → render()](views/profitability.py#L10) | Adună venitul și costul de mentenanță pe categorie și an; afișează avertizarea despre acoperirea Recorded. |
| Calculul profitului și marjei | [serializers.py → profitability()](serializers.py#L9) | Unește veniturile cu costurile; `profit = revenue - cost`, iar marja este procentuală și rămâne goală la venit zero. |
| Profilul clienților | [views/customer_profile.py → render()](views/customer_profile.py#L9) | Construiește gruparea pe vârstă/membership/date sintetice și detaliile pe modele. `row_pct` este ponderea categoriei în grupa respectivă. |
| Drill-down în grupul de clienți | [views/common.py → sync_profile_group()](views/common.py#L45) | Mută selecția din grafic în filtrul grupei. |
| Pagina prognozei | [views/revenue_forecast.py → render()](views/revenue_forecast.py#L12) | Citește venitul lunar, solicită metoda comună de prognoză și construiește graficul cu istoric și estimări. |
| Pregătirea seriei lunare | [forecasting.py → prepare_monthly_series()](forecasting.py#L9) | Transformă lunile într-un index lunar. Pagina originală interpolează golurile; Exports furnizează deja lunile complete cu zero pentru goluri. |
| Metodele de prognoză | [forecasting.py → forecast_monthly()](forecasting.py#L19) | Ramurile Seasonal, Linear trend și Average growth; calculează lunile viitoare și banda orientativă. |
| Tabelul rezultat al prognozei | [serializers.py → forecast()](serializers.py#L17) | Construiește coloanele month, forecast_revenue, lower_95 și upper_95. Ultimele două sunt denumiri interne, nu o validare a probabilității de 95%. |
| Scenariul de preț: interfață | [views/price_impact.py → render()](views/price_impact.py#L11) | Alege schimbarea prețului, elasticitatea și categoria, apoi raportează efectul calculat asupra venitului de bază din 2025. |
| Scenariul de preț: calcul | [serializers.py → price_scenario()](serializers.py#L27) | `scenario = baseline × (1 + price_change) × (1 + elasticity × price_change)`; calculează delta și delta_pct. |
| Intrarea în pagina Exports | [frontend/exports.py → render()](frontend/exports.py#L174) | Afișează formularul filtrelor, aplică selecția și apelează secțiunile independente. `views/exports.py` reexportă această funcție pentru meniu. |
| Opțiunile filtrelor Exports | [services/exports.py → filter_options()](services/exports.py#L185) | Citește limitele de dată, statele/filialele și categoriile pentru controale; nu desenează interfața. |
| Condițiile SQL pentru export | [services/exports.py → where_for_export()](services/exports.py#L9) | Construiește WHERE cu placeholders `?`; filtrează după data și locația preluării, categorie și text. |
| Rezervările filtrate | [services/exports.py → load_bookings()](services/exports.py#L64) | Unește rezervările cu plățile și metodele de plată; păstrează rezultatul în cache separat de setările vizuale. |
| Analiza descriptivă și plățile | [services/exports.py → analysis()](services/exports.py#L81) | Calculează totaluri, agregări lunare/pe categorie/pe stat, mediile, ponderile și distribuția metodelor de plată. Pregătește și lunile complete pentru prognoză. |
| Scorul statelor: calcul | [services/exports.py → score_states()](services/exports.py#L31) | Normalizează cele trei măsuri, aplică ponderile și clasifică rezultatul Low/Medium/High. |
| Scorul statelor: controale | [frontend/exports.py → scores_section()](frontend/exports.py#L34) | Fragment separat pentru ponderi și praguri; salvează scorul curent pentru Excel. |
| Prognoza exportată: controale | [frontend/exports.py → forecast_section()](frontend/exports.py#L59) | Fragment separat pentru metodă și orizont; afișează prognoza și avertizează când valorile sunt negative. |
| Prognoza exportată: calcul cache | [services/exports.py → prediction()](services/exports.py#L140) | Apelează metodele comune folosind seria pregătită; salvează rezultatul în cache în funcție de serie, metodă și orizont. |
| Harta și checkbox-ul markerelor | [frontend/exports.py → maps_section()](frontend/exports.py#L89) | Un singur grafic; checkbox-ul Show state markers transmite True/False. Pregătește separat downloadul HTML. |
| Culorile și cercurile de pe hartă | [frontend/maps.py → make_state_map()](frontend/maps.py#L27) | Creează Choropleth; dacă show_markers este True adaugă Scattergeo pe aceeași hartă. Constantele STATE_COLOR_SCALE și STATE_CENTERS sunt la începutul fișierului. |
| Generarea HTML și pie-ului de plăți | [frontend/maps.py → build_map_html()](frontend/maps.py#L63) | Serializează harta și diagrama metodelor de plată în HTML și completează șablonul; pie-ul folosește numărul tranzacțiilor. |
| Butonul Excel și descărcarea | [frontend/exports.py → workbook_section()](frontend/exports.py#L116) | Citește setările curente, cere tabelele și workbook-ul, apoi oferă fișierul cu st.download_button(). Detaliile individuale sunt opționale. |
| Pregătirea foilor Excel | [services/exports.py → workbook_tables()](services/exports.py#L148) | Pregătește Summary, Monthly, By Category, By State, Payment Methods, Forecast, Settings și, opțional, Booking Detail. |
| Scrierea fișierului Excel | [services/workbook.py → build_excel_workbook()](services/workbook.py#L29) | Scrie datele în BytesIO folosind XlsxWriter, cu gridlines și scroll normal; scrie date/procente numeric, grafice pe foaia Charts și culorile scorului. |
| Construirea bazei | [build_db.py → main()](build_db.py#L13) | Transformă dump-ul PostgreSQL în SQLite și verifică numărul de rânduri și intervalul datelor. |
| Generarea demografiilor | [generate_demographics.py → main()](generate_demographics.py#L87) | Produce venitul, educația și starea civilă sintetice folosind SEED=42 și creează v_customer_profile. |
| Verificarea demografiilor | [generate_demographics.py → validate()](generate_demographics.py#L197) | Verifică rândurile, valorile lipsă, categoriile și cheile externe, apoi afișează statistici de asociere. |

### Formulele principale și locul exact al calculului

**Venit înregistrat, durată și venit estimat:** în [models.py](models.py), constanta `BOOKING_VIEW` definește SQL-ul pentru `v_booking`. Subinterogarea peste `payments` adună plățile pe `booking_id`; `days` rotunjește durata în sus și impune minimum o zi; `est_revenue` aplică rata zilnică și discountul. `COST_VIEW` definește `v_costs`. Aceste calcule nu sunt în butonul de download.

**Analiză descriptivă:** în `services/exports.py → analysis()`, funcția internă `aggregate(field)` grupează separat pe `month`, `category` și `state`:

```python
frame["average_revenue_per_booking"] = frame.revenue / frame.bookings
frame["paid_share_pct"] = 100 * frame.paid_bookings / frame.bookings
```

`paid_bookings` numără rezervările care au o valoare `recorded_revenue`, inclusiv o eventuală plată de zero. Nu dovedește achitarea integrală a rezervării. Pentru suma agregată, lipsa plății contribuie cu zero; în foaia de detalii valoarea lipsă rămâne goală. Agregările de venit sunt mereu pe baza Recorded/Estimated aleasă. Distribuția metodelor de plată folosește întotdeauna sumele Recorded, indiferent de baza aleasă.

**Ponderile:** în `services/exports.py → score_states()`, fiecare măsură este normalizată prin `100 × (valoare − minim) / (maxim − minim)`, apoi se face media ponderată. Măsurile sunt rezervările, venitul și acoperirea cu plăți. Valori pozitive identice primesc 50; toate valorile zero primesc 0. Ponderile sunt împărțite la totalul lor. Exemplu: scoruri 100, 50, 25 cu ponderi 40, 40, 20 produc `(100×40 + 50×40 + 25×20)/100 = 65`. Cu praguri 40 și 70, acesta este Medium. Un scor exact 70 este High. Clasamentul este relativ la statele filtrate și nu măsoară profitul.

**Prognoză:** în `forecasting.py → forecast_monthly()`, Seasonal repetă modelul ultimelor luni și, când există 24 luni, aplică raportul anual; Linear trend folosește `np.polyfit()`/`np.polyval()`; Average growth folosește media variațiilor procentuale și creștere compusă. Banda orientativă este `prognoză ± 1.96 × abaterea standard a diferențelor lunare`. Exports elimină lunile parțiale de la capetele filtrului în `services/exports.py → analysis()`. Dacă alegi 15 ianuarie–10 martie, doar februarie intră în istoria prognozei și prima estimare este pentru martie. Tabelele descriptive păstrează toate rezervările din intervalul ales.

**Metode de plată:** în `services/exports.py → analysis()`, blocul `payments` grupează după `payment_method`: `transactions` este numărul înregistrărilor, iar `amount` este suma `recorded_revenue`. În `frontend/maps.py → build_map_html()`, `px.pie(..., values="transactions")` face feliile după număr, nu după valoarea plăților.

**Cercurile hărții:** în `frontend/maps.py → make_state_map()`, diametrul este `9 + 34 × valoare / maxim`, în pixeli, pentru statele cu centru cunoscut. Poziția este centrul aproximativ al statului. Dimensiunea este un indiciu vizual; aria cercului nu este proporțională matematic cu venitul sau numărul rezervărilor. Checkbox-ul din `maps_section()` activează aceeași reprezentare și în HTML-ul pregătit.

### Fișierele de interfață și traseul unui export

- [frontend/assets/sidebar.css](frontend/assets/sidebar.css): stilul sidebar-ului, încărcat de `app.py → main()`.
- [frontend/templates/map.html](frontend/templates/map.html): structura și stilul raportului HTML; are o singură zonă pentru hartă, tabelul statelor și graficul plăților.
- [frontend/exports.py](frontend/exports.py): controale Streamlit, tabele, grafice, mesaje și butoane. `@st.fragment` izolează actualizarea secțiunilor.
- [services/exports.py](services/exports.py): SQL, agregări, scoruri și pregătirea tabelelor, fără comenzi de desenare a interfeței.
- [services/workbook.py](services/workbook.py): formatare și serializare Excel; foaia Charts separă graficele de date.
- [exporters.py](exporters.py) și [db.py](db.py): importuri de compatibilitate; implementările sunt în modulele către care fac trimitere.

Traseul Excel este `workbook_section()` → `workbook_tables()` → `build_excel_workbook()` → `st.download_button()`. Traseul HTML este `maps_section()` → `make_state_map()` → `build_map_html()` → `st.download_button()`. Fișierele sunt construite în memorie și păstrate în sesiune ca instantanee ale setărilor de la pregătire. Schimbarea filtrelor de date ori a bazei venitului șterge instantaneele; după schimbarea scorului sau prognozei, pregătește Excel-ul din nou pentru a include modificările.

### De unde provin funcționalitățile de export

| Funcționalitate | Cerință sau alegere de implementare |
| --- | --- |
| Excel descriptiv și predictiv | Grila Tema 2, C2; prognoza venitului apare și în cerința domeniului de închirieri. |
| Filtre, liste și căutare text | Grila Tema 2, C3; câmpurile exacte sunt alese pentru datele disponibile. |
| Grafice pe hartă | Grila Tema 2, C2; harta HTML pe state este soluția implementată. |
| Ponderi, praguri și formatare condițională | Inspirate de exemplul din image.png; rankingul statelor și indicatorii aleși nu sunt impuși explicit de cerința închirierilor. |
| Structura metodelor de plată | Inspirată de exemplul din image1.png; este o analiză suplimentară, nu o cerință explicită a domeniului. |
| Summary, Settings și detalii opționale | Adăugate pentru înțelegerea și verificarea rezultatelor; denumirile exacte ale foilor nu sunt prescrise. |
| Ghidul de prezentare | Susține livrabilul de surse/date/prezentare din C4. |

### Cum verifici implementarea

[Testele din tests/test_exports.py](tests/test_exports.py) verifică totalurile față de tabelele sursă, mediile, limitele lunilor prognozei, scorurile și valorile/formatul Excel. Verifică și harta unică cu markere activate/dezactivate și corespondența cu HTML-ul exportat.

```bash
python -m unittest discover -s tests -v
```

Pentru comenzile exacte de instalare, pornire, reconstruire a bazei și publicare pe GitHub, consultă [README.md](README.md).
