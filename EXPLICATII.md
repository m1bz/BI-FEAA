# Explicația proiectului, pe înțelesul tuturor

Documentul acesta te ajută să prezinți aplicația cuiva. Ideea principală este simplă: avem date despre rezervări auto, le organizăm într-o bază locală și le afișăm în grafice și tabele, ca să fie mai ușor de înțeles și comparat.

## Pe scurt, ce face aplicația

Aplicația răspunde la întrebări precum: ce categorii sunt rezervate mai des, ce venituri și costuri sunt înregistrate, ce categorii aleg diferite grupuri de clienți, cum ar putea evolua veniturile (cu benzi de încredere configurabile) și ce ar însemna o schimbare de preț față de un an de bază ales dinamic.

Este un **dashboard de analiză**, nu un site pentru rezervarea mașinilor.

## Stack-ul tehnic

- **Python** — limbajul folosit pentru logica aplicației.
- **Streamlit** — construiește interfața web: pagini, meniuri, filtre, tabele și controale.
- **SQLite** — baza de date locală, stocată în `data/carrental.db`; nu cere un server separat.
- **pandas** — organizează rezultatele interogărilor și calculează totaluri și procente.
- **Plotly** — creează grafice interactive și harta pe state.
- **streamlit-plotly-events2** — transmite aplicației click-urile făcute pe pie chart, astfel încât o felie să poată deschide detaliile categoriei.
- **XlsxWriter** și **ReportLab** — generează rapoartele descărcabile Excel și PDF.
- **NumPy** — generează date demografice sintetice, repetabil, folosind seed-ul 42, și calculează benzile prognozei.

## Cum circulă datele

1. Fișierul SQL original conține tabelele și datele companiei de închirieri.
2. `build_db.py` transformă dump-ul PostgreSQL pentru SQLite și creează `data/carrental.db`.
3. `generate_demographics.py` adaugă, în tabele separate, venit, educație și stare civilă generate pentru clienții existenți.
4. `models.py` definește modelele de venit (`REVENUE_BASES`), view-urile SQL de analiză (`v_booking`, `v_costs`) și interogările parametrizate.
5. `forecasting.py` conține pregătirea seriilor lunare, metodele de prognoză, backtest-ul MAE și calculul dinamic al benzilor de încredere.
6. `views/` conține cele șase pagini ale dashboard-ului; `services/` conține logica de agregare și export (Excel, hartă HTML, PDF), iar `assets/` păstrează CSS-ul și șablonul HTML.
7. `app.py` pornește interfața, calculează dinamic acoperirea plăților din bază și afișează pagina selectată.

## Modelele flexibile de venit (`Revenue basis`)

Selectorul **Revenue basis** se află în sidebar și se aplică tuturor paginilor și exporturilor care folosesc venit. Opțiunile sunt definite central în `models.py` (`REVENUE_BASES`):

1. **Recorded payments (`recorded_revenue`)** — adună sumele găsite efectiv în `payments.amount`. Acoperă doar rezervările cu plată înregistrată; procentul exact de acoperire este calculat dinamic din baza de date.
2. **Estimated (daily net) (`est_revenue`)** — `tarif zilnic × zile × (1 − discount)` pentru toate rezervările.
3. **Estimated (daily gross) (`est_gross_revenue`)** — `tarif zilnic × zile`, înainte de aplicarea discountului.
4. **Estimated (weekly + daily net) (`est_weekly_revenue`)** — folosește `rates.weekly_rate` pentru săptămânile întregi și `rates.daily_rate` pentru zilele rămase, net de discount: `((zile ÷ 7) × weekly_rate + (zile mod 7) × daily_rate) × (1 − discount)`.
5. **Estimated (daily net + insurance) (`est_total_with_insurance`)** — adaugă la estimatul zilnic net costul asigurării (`insurance_types.daily_cost × zile`) pentru rezervările care au asigurare în `insurances`.

Durata este diferența dintre preluare și predare, rotunjită în sus la zile întregi, cu minimum o zi. Setul de date nu precizează moneda acestor tarife.

## Paginile dashboard-ului

### 1. Rental mix

Arată numărul și ponderea rezervărilor pentru fiecare categorie. Poți filtra după an.

- Graficul cu bare compară numărul de rezervări; pie chart-ul arată ponderea categoriilor.
- Click pe bară sau felie intră în categoria respectivă și afișează modelele ei.
- **← All categories** revine la lista completă.

### 2. Profitability

Compară venitul (pe baza selectată), mentenanța, profitul și marja pe categorie și an:

- `profit = venit − cost mentenanță`
- `marjă = profit / venit × 100`

Dacă este selectată baza **Recorded payments**, avertizarea afișează dinamic procentul real de acoperire al plăților față de mentenanța pe întreaga flotă.

### 3. Customer profile

Alegi o dimensiune: **Age band**, **Membership**, **Income band**, **Education** sau **Marital status**. Ultimele trei sunt marcate **GENERATED**. Click pe bară sau alegerea grupei din sidebar face drill-down la modelele acelei grupe.

### 4. Revenue forecast

Graficul liniar arată venitul lunar istoric și valorile estimate după ultima lună disponibilă. Controalele din sidebar permit alegerea:

- **Orizontului** (1–24 luni).
- **Categoriei** (`All` sau o categorie specifică).
- **Metodei**: **Seasonal**, **Linear trend** sau **Average growth**.
- **Mod de calcul pentru interval (`Forecast bounds`)**:
  - **Historical variation**: alegi **Confidence band** (`80%`, `90%`, `95%`, `99%` sau `No band`, corespunzătoare valorilor $Z \in \{1.2816, 1.6449, 1.96, 2.5758, 0\}$) și opțiunea **Scale band with horizon** (când este activată, lățimea benzii crește cu $\sqrt{h}$ pentru luna viitoare $h$).
  - **Custom margins**: introduci direct procentele **Below forecast (%)** și **Above forecast (%)** aplicate magnitudinii prognozei fiecărei luni (nu reprezintă un interval statistic).

Coloanele de interval sunt `lower_bound` și `upper_bound` (etichetate dinamic după nivelul de încredere ales).

### 5. Price impact

Alegi **anul de bază** dinamic din anii disponibili în baza de date (plus opțiunea **All years**), modificarea de preț, modificarea cererii (introdusă direct de utilizator) și categoria:

`venit scenariu = venit de bază × (1 + schimbare preț) × (1 + schimbare cerere)`

Pagina afișează veniturile înainte și după, diferența procentuală și schimbarea de cerere de prag (break-even) care ar păstra venitul la nivelul de bază.

### 6. Exports

În **Exports**, filtrele principale sunt perioada de preluare, statul și categoria (cu filiala și căutarea text în **Advanced location filters**).

- **Summary** prezintă metricile principale, concluziile și tabelul pe categorii.
- **Forecast** include metoda, orizontul, banda de încredere dinamică (`80%`–`99%` / `No band`), opțiunea de scalare cu $\sqrt{h}$, graficul cu bandă și eroarea istorică MAE.
- **Map and states** oferă harta interactivă cu markere opționale și scorarea relativă configurabilă a statelor, plus descărcarea raportului HTML.
- **Downloads** pregătește workbook-ul **Excel** (cu etichete dinamice pentru bound-uri și setările folosite în foaia `Settings`) și raportul **PDF** printabil.

## Tabelele noi pentru clienți

Datele originale nu conțin venit, educație sau stare civilă. Generatorul (`generate_demographics.py`, seed **42**) adaugă tabelele `education_levels`, `marital_statuses`, `income_bands` și `customer_demographics`, plus view-ul `v_customer_profile`, fără a modifica tabelele originale.

## Unde se află fiecare funcționalitate în cod

| Funcționalitate | Fișier și funcție | Ce face codul |
| --- | --- | --- |
| Pornire, sidebar și baza venitului | [app.py → main()](app.py#L28) | Configurează pagina, încarcă `assets/sidebar.css`, afișează selectorul `Revenue basis` și acoperirea calculată dinamic. |
| View-uri SQL și modele de venit | [models.py → ensure_views()](models.py#L98) | Definește `REVENUE_BASES`, creează/actualizează `v_booking` și `v_costs` când definiția diferă. |
| Acoperirea dinamică a plăților | [models.py → booking_payment_coverage()](models.py#L139) | Calculează din SQLite numărul și procentul rezervărilor care au plăți înregistrate. |
| Numărul și ponderea rezervărilor | [views/rental_mix.py → render()](views/rental_mix.py#L10) | SQL `COUNT(*)` și `share_pct`, filtru pe an și drill-down prin bar/pie chart. |
| Profitabilitate și calcul profit | [views/profitability.py → compute_profitability()](views/profitability.py#L9) | Unește veniturile cu costurile; `profit = revenue - cost`, marjă procentuală și rezultat pe rezervare. |
| Profilul clienților | [views/customer_profile.py → render()](views/customer_profile.py#L9) | Gruparea pe vârstă/membership/date sintetice și drill-down pe modele. |
| Pagina prognozei | [views/revenue_forecast.py → render()](views/revenue_forecast.py#L29) | Filtre pe orizont, categorie, metodă, benzi statistice dinamice (`80%`–`99%` / `No band` + $\sqrt{h}$) sau margini procentuale personalizate (`Custom margins`). |
| Metode și benzi dinamice | [forecasting.py → forecast_monthly()](forecasting.py#L43) | Seasonal, Linear trend și Average growth + `lower_bound` / `upper_bound` dinamice. |
| Scenariul de preț | [views/price_impact.py → render()](views/price_impact.py#L19) | Selector dinamic de an, preț, cerere și categorie; `compute_price_scenario()` calculează delta. |
| Pagina Exports | [views/exports.py → render()](views/exports.py#L275) | Aplică filtrele și coordonează tab-urile Summary, Forecast, Map and states și Downloads. |
| Agregări și filtre Exports | [services/exports.py → analysis()](services/exports.py#L84) | Execută interogarea parametrizată pentru orice bază din `REVENUE_BASES` și agregă pe lună/categorie/stat/plăți. |
| Hartă și HTML exportat | [services/maps.py → make_state_map()](services/maps.py#L30) | Creează Choropleth + markere opționale și completează `assets/map.html`. |
| Scriere Excel | [services/workbook.py → build_excel_workbook()](services/workbook.py#L39) | Generează workbook-ul `XlsxWriter` cu etichete dinamice de interval, grafice și formatare condițională. |
| Raport PDF | [services/pdf.py → build_pdf_report()](services/pdf.py#L19) | Construiește PDF-ul printabil cu ReportLab. |
| Construirea bazei | [build_db.py → main()](build_db.py#L13) | Transformă dump-ul PostgreSQL în SQLite și verifică numărul de rânduri. |
| Generarea demografiilor | [generate_demographics.py → main()](generate_demographics.py#L87) | Produce venitul, educația și starea civilă sintetice cu `SEED=42`. |
| Export CSV pentru PowerPivot (Tema 3) | [powerpivot/export_data.py → main()](powerpivot/export_data.py#L137) | Exportă 11 tabele curate star-schema (inclusiv `dim_calendar.csv`) pentru Excel PowerPivot; vezi [powerpivot/GHID_POWERPIVOT.md](powerpivot/GHID_POWERPIVOT.md). |

## Cum verifici implementarea

Testele din [tests/test_exports.py](tests/test_exports.py) și [tests/test_core.py](tests/test_core.py) verifică reconcilierea cu baza sursă, toate modelele flexibile de venit, limitele lunilor, benzile dinamice și scalarea cu $\sqrt{h}$, scorurile statelor, fișierul Excel și harta HTML:

```bash
python -m unittest discover -s tests -v
```
