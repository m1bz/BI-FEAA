# Ghid Homework 3 — Excel PowerPivot (`BI-hw3`)

Acest folder conține tot ce îți trebuie ca să construiești rapid modelul **PowerPivot** în Excel (Windows) pentru **Tema 3 (`BI-hw3`)**, exact pe grila profesorului (`C1`–`C5`).

> Fișierele CSV din `powerpivot/data/` sunt deja validate (chei primare unice, zero chei străine lipsă) și se pot regenera oricând cu:
> ```bash
> python powerpivot/export_data.py
> ```

---

## 1. Tabelele pregătite (`powerpivot/data/`)

| Fișier | Rânduri | Rol în PowerPivot |
| --- | ---: | --- |
| `fact_bookings.csv` | 100.000 | Tabela centrală de rezervări (date, durată, ID-uri) |
| `fact_payments.csv` | 35.000 | Plățile înregistrate efectiv |
| `fact_maintenances.csv` | 500 | Costurile de mentenanță pe mașină și dată |
| `fact_insurances.csv` | 8.000 | Asigurările asociate rezervărilor |
| `dim_calendar.csv` | 2.192 | Calendar complet `2020-01-01` – `2025-12-31` |
| `dim_location.csv` | 12 | State, orașe și filiale |
| `dim_vehicle.csv` | 1.200 | Categorie, producător, model, an, tarife (`daily_rate`, `weekly_rate`, `hourly_rate`) |
| `dim_customer.csv` | 4.000 | Clienți, membership + demografii **sintetice** (`is_synthetic = 1`) |
| `dim_discount.csv` | 4 | Coduri și procente de discount |
| `dim_payment_method.csv` | 4 | Metode de plată |
| `dim_insurance_type.csv` | 4 | Tipuri de asigurare și cost zilnic |

### Import în Excel PowerPivot
1. Deschide un fișier Excel nou și salvează-l ca `BI_hw3_CarRental_PowerPivot.xlsx`.
2. Activează **Power Pivot** (`File → Options → Add-ins → COM Add-ins → Microsoft Power Pivot for Excel`).
3. **Power Pivot → Manage → From Other Sources → Text File** (sau **Data → From Text/CSV → Load To → Only Create Connection + Add this data to the Data Model**).
4. Importă toate cele **11 fișiere CSV** din `powerpivot/data/`.
5. În `dim_calendar`, setează **Design → Mark as Date Table → `date`**.
6. Verifică tipurile coloanelor:
   - `date`, `booking_date`, `pickup_date`, `dropoff_date`, `payment_date`, `start_date`, `end_date`, `birth_date` → **Date**
   - `amount`, `cost`, `daily_rate`, `weekly_rate`, `hourly_rate`, `daily_cost`, `income_usd` → **Decimal Number** / **Currency**
   - `rental_days`, `discount_percent`, `year`, `quarter_num`, `month_num`, ID-uri → **Whole Number**

---

## 2. Relațiile din Data Model (`C1` — fără erori semantice)

În **Diagram View**, creează exact aceste relații (toate `1` → `*` sau `1` → `1`):

| Tabela „1” (unică) | Coloana | → Tabela „*” | Coloana | Activă? |
| --- | --- | --- | --- | --- |
| `dim_calendar` | `date` | `fact_bookings` | `pickup_date` | **Da** |
| `dim_location` | `location_id` | `fact_bookings` | `pickup_location_id` | **Da** |
| `dim_location` | `location_id` | `fact_bookings` | `dropoff_location_id` | **Nu** *(inactivă)* |
| `dim_vehicle` | `vehicle_id` | `fact_bookings` | `vehicle_id` | **Da** |
| `dim_customer` | `customer_id` | `fact_bookings` | `customer_id` | **Da** |
| `dim_discount` | `discount_id` | `fact_bookings` | `discount_id` | **Da** |
| `dim_vehicle` | `vehicle_id` | `fact_maintenances` | `vehicle_id` | **Da** |
| `dim_calendar` | `date` | `fact_maintenances` | `start_date` | **Da** |
| `fact_bookings` | `booking_id` | `fact_payments` | `booking_id` | **Da** |
| `dim_payment_method` | `payment_method_id` | `fact_payments` | `payment_method_id` | **Da** |
| `dim_calendar` | `date` | `fact_payments` | `payment_date` | **Nu** *(inactivă)* |
| `fact_bookings` | `booking_id` | `fact_insurances` | `booking_id` | **Da** |
| `dim_insurance_type` | `insurance_type_id` | `fact_insurances` | `insurance_type_id` | **Da** |

> **De ce `payment_date` și `dropoff_location_id` sunt inactive?** Ca să nu apară drumuri ambigue în PowerPivot (eroare semantică). Toate filtrele `Year/Month`, `Category` și `State` vor filtra corect și rezervările, și mentenanța.

---

## 3. Ierarhii (`C2` & `C3`)

În **Diagram View**, dă click dreapta pe fiecare tabel → **Create Hierarchy**:

1. **`dim_calendar` → `Calendar Hierarchy`:** `year` → `quarter` → `year_month` → `date`
2. **`dim_location` → `Location Hierarchy`:** `state` → `city` → `branch_name`
3. **`dim_vehicle` → `Fleet Hierarchy`:** `category` → `manufacturer` → `model`
4. **`dim_customer` → `Customer Profile Hierarchy`:** `membership_tier` → `income_band` → `education` *(notă: `income_band` și `education` sunt sintetice!)*

*(Bonus: pe `dim_calendar[month_name]`, setează **Sort by Column → `month_num`** ca lunile să nu apară alfabetic.)*

---

## 4. Coloane calculate / clonate cu `RELATED()` (`C2` & `C3`)

În **Data View**, pe tabela **`fact_bookings`**, adaugă coloanele calculate (exact copy-paste):

```dax
Category_Name = RELATED(dim_vehicle[category])
```
```dax
Pickup_State = RELATED(dim_location[state])
```
```dax
Membership_Tier = RELATED(dim_customer[membership_tier])
```
```dax
Daily_Rate = RELATED(dim_vehicle[daily_rate])
```
```dax
Weekly_Rate = RELATED(dim_vehicle[weekly_rate])
```
```dax
Discount_Pct = RELATED(dim_discount[discount_percent])
```
```dax
Customer_Age_At_Pickup =
VAR YearsDiff = YEAR(fact_bookings[pickup_date]) - YEAR(RELATED(dim_customer[birth_date]))
VAR BeforeBirthday =
    IF(
        MONTH(fact_bookings[pickup_date]) < MONTH(RELATED(dim_customer[birth_date]))
            || (
                MONTH(fact_bookings[pickup_date]) = MONTH(RELATED(dim_customer[birth_date]))
                && DAY(fact_bookings[pickup_date]) < DAY(RELATED(dim_customer[birth_date]))
            ),
        1,
        0
    )
RETURN YearsDiff - BeforeBirthday
```
```dax
Age_Band =
SWITCH(
    TRUE(),
    fact_bookings[Customer_Age_At_Pickup] < 18, "Under 18",
    fact_bookings[Customer_Age_At_Pickup] < 30, "18-29",
    fact_bookings[Customer_Age_At_Pickup] < 40, "30-39",
    fact_bookings[Customer_Age_At_Pickup] < 50, "40-49",
    fact_bookings[Customer_Age_At_Pickup] < 60, "50-59",
    "60+"
)
```
```dax
Est_Revenue_Gross = fact_bookings[rental_days] * fact_bookings[Daily_Rate]
```
```dax
Est_Revenue_Net = fact_bookings[Est_Revenue_Gross] * (1 - fact_bookings[Discount_Pct] / 100)
```
```dax
Est_Revenue_Weekly_Net =
(
    INT(fact_bookings[rental_days] / 7) * fact_bookings[Weekly_Rate]
    + MOD(fact_bookings[rental_days], 7) * fact_bookings[Daily_Rate]
) * (1 - fact_bookings[Discount_Pct] / 100)
```
```dax
Insurance_Cost =
VAR DailyIns = RELATED(dim_insurance_type[daily_cost])
RETURN IF(ISBLANK(DailyIns), 0, DailyIns * fact_bookings[rental_days])
```
*(Atenție: `Insurance_Cost` se poate calcula direct în **`fact_insurances`**: `=RELATED(dim_insurance_type[daily_cost]) * RELATED(fact_bookings[rental_days])`, iar în măsuri o aduni curat cu `SUM(fact_insurances[Insurance_Cost])`!)*

---

## 5. Măsuri DAX cu funcții de agregare diferite (`C2`)

În zona de măsuri (jos în **Data View**), pe `fact_bookings` (sau un tabel separat de măsuri):

```dax
Total Bookings := COUNTROWS(fact_bookings)
```
```dax
Unique Customers := DISTINCTCOUNT(fact_bookings[customer_id])
```
```dax
Total Recorded Revenue := SUM(fact_payments[amount])
```
```dax
Paid Bookings := COUNTROWS(fact_payments)
```
```dax
Payment Coverage % := DIVIDE([Paid Bookings], [Total Bookings], 0)
```
```dax
Total Est Revenue Net := SUM(fact_bookings[Est_Revenue_Net])
```
```dax
Total Est Revenue Gross := SUM(fact_bookings[Est_Revenue_Gross])
```
```dax
Total Est Weekly Net := SUM(fact_bookings[Est_Revenue_Weekly_Net])
```
```dax
Avg Revenue per Booking (Est) := AVERAGE(fact_bookings[Est_Revenue_Net])
```
```dax
Avg Rental Days := AVERAGE(fact_bookings[rental_days])
```
```dax
Min Booking Est Revenue := MIN(fact_bookings[Est_Revenue_Net])
```
```dax
Max Booking Est Revenue := MAX(fact_bookings[Est_Revenue_Net])
```
```dax
Total Maintenance Cost := SUM(fact_maintenances[cost])
```
```dax
Profit After Maintenance (Est) := [Total Est Revenue Net] - [Total Maintenance Cost]
```
```dax
Margin % (Est) := DIVIDE([Profit After Maintenance (Est)], [Total Est Revenue Net], 0)
```
```dax
Profit After Maintenance (Recorded) := [Total Recorded Revenue] - [Total Maintenance Cost]
```
```dax
Bookings at Dropoff (Inactive Rel) :=
CALCULATE(
    [Total Bookings],
    USERELATIONSHIP(fact_bookings[dropoff_location_id], dim_location[location_id])
)
```

*(Observi că folosești: `COUNTROWS`, `DISTINCTCOUNT`, `SUM`, `AVERAGE`, `MIN`, `MAX`, `DIVIDE`, `CALCULATE`, `USERELATIONSHIP` — acoperă complet „measures with dif.agreg.fct.”!)*

---

## 6. KPI-uri în PowerPivot (`C3`)

Din **Power Pivot → KPIs → Create KPI**:

1. **KPI `Margin % (Est)`:**
   - Base field: `[Margin % (Est)]`
   - Define target value → **Absolute value:** `0.95` (95%)
   - Praguri: Roșu `< 0.85`, Galben `0.85 – 0.95`, Verde `>= 0.95`
2. **KPI `Payment Coverage %`:**
   - Base field: `[Payment Coverage %]`
   - Target value → **Absolute value:** `0.40` (40%)
   - Praguri: Roșu `< 0.30`, Galben `0.30 – 0.40`, Verde `>= 0.40`
3. **KPI `Avg Revenue per Booking (Est)`:**
   - Base field: `[Avg Revenue per Booking (Est)]`
   - Target value → **Absolute value:** `500`
   - Praguri: Roșu `< 350`, Galben `350 – 500`, Verde `>= 500`

*(Pe baza de date de test, `Total Est Revenue Net` ≈ `46.7M`, `Total Maintenance Cost` e mult mai mic → poți ajusta ușor pragul KPI-ului de marjă ca să apară toate culorile roșu/galben/verde între categorii sau între variantele `Recorded` vs `Estimated`!)*

---

## 7. Dashboard-ul în Excel (`C2` & `C3`)

Creează 2–3 foii curate (ex: `Overview`, `Fleet & Profitability`, `Customers & Payments`) cu:

1. **PivotTable cu ierarhie + Expand/Collapse:**
   - Rows: `Fleet Hierarchy` (`category → manufacturer → model`) sau `Location Hierarchy` (`state → city → branch_name`).
   - Activează **PivotTable Analyze → Buttons (+/− Expand/Collapse)**.
   - Values: `[Total Bookings]`, `[Total Est Revenue Net]`, `[Total Recorded Revenue]`, `[Total Maintenance Cost]`, `[Margin % (Est)]` (cu Status KPI!).
2. **Slicers & Timeline conectate la toate PivotTable-urile (`Report Connections`):**
   - Slicers: `dim_calendar[year]`, `dim_vehicle[category]`, `dim_location[state]`, `dim_customer[membership_tier]`.
   - Timeline: `dim_calendar[date]`.
3. **Formate diferite de grafice (`diff. graph. formats`):**
   - **Line Chart:** evoluția lunară (`year_month` → `[Total Est Revenue Net]` vs `[Total Recorded Revenue]`).
   - **Clustered Column / Bar Chart:** `[Total Bookings]` pe `Fleet Hierarchy` (cu butoane de drill-down!).
   - **Doughnut / Pie Chart:** structura tranzacțiilor pe `payment_method`.
   - **Combo Chart (Column + Line pe axa secundară):** venit și cost de mentenanță (bare) + `[Margin % (Est)]` (linie).
   - **Treemap sau Stacked Bar 100%:** categoriile auto în funcție de `Age_Band` sau `income_band` *(marcat clar „Synthetic”)*.

---

## 8. Checklist final pentru `BI-hw3`

- [ ] **C1 (No semantic errors):** relații corecte, fără drumuri ambigue (`payment_date` și `dropoff_location_id` inactive), `dim_calendar` marcată ca *Date Table*.
- [ ] **C2 (Tables, charts, hierarchies, measures, derived):** 4 ierarhii, coloane calculate (`Est_Revenue_Net`, `Est_Revenue_Weekly_Net`, `Age_Band`), măsuri cu `SUM`, `COUNTROWS`, `DISTINCTCOUNT`, `AVERAGE`, `MIN`, `MAX`, `DIVIDE`.
- [ ] **C3 (Interactivity, `RELATED`, KPIs, formats):** butoane Expand/Collapse, slicers + Timeline conectate (`Report Connections`), coloane clonate cu `RELATED()`, 3 KPI-uri vizibile, 4–5 tipuri diferite de grafice.
- [ ] **C4 (Folder + data source + presentation):** predai `BI_hw3_CarRental_PowerPivot.xlsx` + folderul `powerpivot/data/` + `PRESENTATION.md` (menționezi clar că `dim_customer` conține demografii sintetice `is_synthetic = 1`).
- [ ] **C5 (Originality):** comparație multi-basis (`Recorded` vs `Daily Net` vs `Weekly+Daily` vs `Gross`), analiză `UserRelationship` la `dropoff_location_id`, KPI-uri de business pe închirieri auto.
