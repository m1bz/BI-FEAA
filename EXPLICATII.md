# Cum funcționează aplicația

Acest document explică pe scurt ce se întâmplă în aplicația de analiză pentru închirieri auto și cum trebuie interpretate rezultatele.

## Fluxul datelor

1. `data/car-rental-sample-database-100k-v2-postgres.sql` este dump-ul original al bazei.
2. `build_db.py` transformă dump-ul pentru SQLite și creează `data/carrental.db`. Verifică numărul de înregistrări și intervalul datelor înainte să considere construirea reușită.
3. `generate_demographics.py` adaugă tabele separate cu venit, educație și stare civilă generate pentru clienții existenți. Scriptul nu modifică rezervările sau celelalte tabele originale.
4. `db.py` conține conexiunea și interogările comune folosite de paginile aplicației.
5. `app.py` afișează filtrele, tabelele și graficele.

Aplicația leagă o rezervare de mașină, model, categorie, tarif și client. Pentru venit, poate folosi plățile efectiv înregistrate sau un calcul estimativ bazat pe tarif.

## Ce arată paginile

### Rental mix

Numără rezervările pe categorii și calculează procentul fiecărei categorii din totalul filtrat. Filtrul de an restrânge analiza la anul ales. Dacă alegi o categorie, tabelul și graficul detaliază modelele din acea categorie.

### Profitability

Adună venitul pe categorie și scade costurile de mentenanță înregistrate pentru vehiculele din categoria respectivă. Profitul este `venit − mentenanță`; marja este `profit / venit × 100`.

Costurile de mentenanță se referă la întreaga flotă. Cu baza **Recorded payments**, venitul include doar rezervările cu plăți înregistrate, așa că venitul acoperă o parte mai mică decât costurile, iar profitul rezultat este subestimat.

### Customer profile

Compară categoria mașinii închiriate cu grupa de vârstă, nivelul de membership, intervalul de venit, educația sau starea civilă. Procentele din tabel sunt procente pe rând: arată distribuția categoriilor în interiorul grupului selectat.

Vârsta din profil este calculată la data de referință 31 decembrie 2025. Venitul, educația și starea civilă poartă eticheta **GENERATED** deoarece au fost adăugate cu date sintetice, nu provin din baza originală.

**Aceste valori demografice au fost generate pentru acest proiect și nu există în setul original de date despre închirieri auto.** Nu trebuie interpretate ca informații reale despre clienți.

### Revenue forecast

Adună venitul pe lună și afișează lunile istorice împreună cu lunile estimate după ultima lună observată. Metodele disponibile sunt:

- **Seasonal:** repetă valoarea aceleiași luni din anul precedent și o ajustează cu raportul dintre totalul ultimelor 12 luni și totalul celor 12 luni anterioare.
- **Linear trend:** continuă o linie ajustată pe istoricul lunar. Este simplă și nu surprinde sezonalitatea.
- **Average growth:** aplică rata medie de schimbare lunară calculată din istoric. Nici această metodă nu modelează explicit sezonalitatea.

Banda din grafic este o măsură orientativă de variație construită din abaterea standard a schimbărilor lunare istorice; nu este o garanție statistică a rezultatului viitor.

### Price impact

Pornește de la venitul din 2025 al categoriei selectate și calculează un scenariu cu prețul modificat:

`venit scenariu = venit bază × (1 + schimbare preț) × (1 + elasticitate × schimbare preț)`

Elasticitatea este o presupunere aleasă în interfață, nu este învățată din rezervările observate. Costurile sunt menținute fixe. Rezultatul arată consecința formulei pentru ipoteza aleasă, nu o prognoză sigură a comportamentului clienților.

## Recorded payments și Estimated

Selectorul **Revenue basis** se aplică tuturor paginilor care folosesc venit.

### Recorded payments

Adună valorile din `payments.amount`, grupate după rezervare. Reprezintă sume efectiv înregistrate în fișierul de date. În setul furnizat, aproximativ 35.000 din cele 100.000 de rezervări au o plată înregistrată; rezervările fără plată nu contribuie la această bază.

### Estimated

Calculează o valoare pentru fiecare rezervare folosind:

`rates.daily_rate × zile închiriate × (1 − discount procentual)`

Durata este diferența dintre preluare și predare, rotunjită în sus la zile întregi și limitată la minimum o zi. Tariful vine din `rates.daily_rate`, asociat categoriei vehiculului: Economy 39, Compact 45, Midsize 55, SUV 75, Minivan 85, Luxury 129. Discountul provine din rezervare.

Aceasta este o estimare teoretică la tariful zilnic. Nu demonstrează că suma respectivă a fost facturată sau încasată. De aceea, **Recorded payments** este potrivit pentru analiza plăților observate, iar **Estimated** oferă acoperire pentru toate rezervările.

## Datele demografice generate

Generatorul folosește NumPy cu seed fix 42 și parcurge clienții în ordinea `customer_id`. Venitul se bazează doar pe vârsta la 31.12.2025, membership și zgomot lognormal: `(24.000 + 950 × vârstă) × multiplicator membership × zgomot`. Valorile sunt limitate între 20.000 și 250.000 USD nominal.

Educația este aleasă cu probabilități diferite în funcție de percentila venitului și grupa de vârstă. Starea civilă este aleasă cu probabilități diferite în funcție de grupa de vârstă. Categoria auto închiriată și tariful mașinii nu sunt folosite la generare.

Generatorul creează tabele de referință pentru intervalele de venit, nivelurile de educație și stările civile. Apoi inserează un rând sintetic pentru fiecare client și creează `v_customer_profile`, care unește aceste date cu clienții și membership-ul.

La rerulare, scriptul înlocuiește doar rândurile din `customer_demographics`; folosește aceeași seed și aceeași ordine, deci rezultatul se reproduce. Tabelele originale despre clienți, rezervări, vehicule, tarife, plăți și mentenanță rămân nemodificate.

## Fișiere importante

- `app.py` — interfața și paginile dashboard-ului.
- `db.py` — conexiune SQLite și funcții comune de interogare.
- `build_db.py` — construirea bazei SQLite din dump-ul sursă.
- `generate_demographics.py` — generarea reproductibilă a câmpurilor demografice sintetice.
- `requirements.txt` — versiunile bibliotecilor Python.
- `data/carrental.db` — baza SQLite folosită la rulare.
- `data/car-rental-sample-database-100k-v2-postgres.sql` — sursa pentru reconstruirea bazei.

Pentru comenzile de instalare, rulare și publicare pe GitHub, consultă [README.md](README.md).
