# 🏊‍♂️ SwimPace

Soukromá klubová aplikace pro správu plavců, trenérů, závodů a výsledků. Každý klub má vlastní oddělený prostor a dashboard. Účty nevznikají veřejnou registrací: kluby a trenérské účty spravuje administrátor, trenér vytváří účty plavců svého klubu.

> ⚠️ **Aktuálně se jedná o prototyp.** Část funkcí popsaných níže je hotová, část je teprve v plánu (viz [Stav projektu](#-stav-projektu) a [Roadmapa](#-roadmapa)).

Inspirace: [Swimpion](https://www.swimpion.cz), Swim.com

---

## 📌 O projektu

Cílem je vytvořit přehledný systém, kde:

- administrátor zakládá kluby, trenérské účty a přiřazuje trenéry ke klubům,
- trenéři spravují plavce a závody pouze v klubech, ke kterým jsou přiřazeni,
- trenéři přihlašují své svěřence na závody a po skončení zadávají skutečné výsledky,
- plavci vidí své závody, časy, umístění, body a osobní rekordy,
- každý uživatel vidí pouze části aplikace odpovídající jeho účtu a klubovým vazbám,
- součástí bude plánování tréninků a statistiky plavců (výsledky, body FINA).
  Evidence docházky je zatím odložená do budoucího rozšíření.

Aplikace **negeneruje náhodné výsledky** – trenér po skončení závodu zadává skutečné časy, umístění a body.

Hlavní tok aplikace:

```text
Administrátor vytvoří klub a trenérský účet
  -> přiřadí trenéra ke klubu
  -> trenér vytvoří účet plavce a aktivní členství
  -> trenér vytvoří závod
  -> trenér přidá disciplíny
  -> trenér přihlásí plavce svého klubu
  -> závod proběhne
  -> po skončení trenér zadá výsledky
  -> plavci daného klubu si zobrazí výsledky
```

---

## 🤖 Technologie

- Python / Django
- MariaDB (cílová databáze)
- Docker Compose (lokální vývoj Django + MariaDB)

---

## 👥 Uživatelské role

### 🛠️ Administrátor
- zakládá a spravuje kluby a účty trenérů,
- přiřazuje trenéry ke klubům a spravuje globální katalogy,
- řeší problematické nebo duplicitní záznamy,
- má přístup ke všem klubům.

### 🧑‍🏫 Trenér
- může působit ve více klubech, pokud ho tam přiřadí administrátor,
- vytváří účty plavců a jejich členství pouze ve svých aktivních klubech,
- nastaví plavci dočasné heslo, které si plavec při prvním přihlášení změní,
- vytváří závody pro svůj klub a přidává k nim disciplíny,
- přihlašuje plavce na disciplíny,
- po skončení závodu zadává a upravuje výsledky,
- sleduje statistiky a přehled klubu.

### 🏊‍♂️ Plavec
- účet a aktivní členství mu vytvoří trenér jeho klubu; veřejná registrace není povolena,
- při prvním přihlášení změní dočasné heslo,
- vidí svůj profil, závody a výsledky v rozsahu svých klubových členství,
- vidí své závody, časy, umístění, body a osobní rekordy,
- **nemůže** měnit oficiální výsledky.

Uživatel může mít současně profil plavce i trenéra. Profily `Plavec` a
`Trener` jsou oddělené od přihlašovacího účtu. Oprávnění trenéra v konkrétním
klubu vychází z jeho aktivního záznamu `TreneriKlubu`, nikoli ze jména nebo
ručně vybrané role v profilu.

### 📋 Přehled oprávnění

| Akce | Administrátor | Trenér (svůj klub) | Plavec s členstvím |
|---|:---:|:---:|:---:|
| Správa klubů a trenérských účtů | ✅ | ❌ | ❌ |
| Přiřazení trenéra ke klubu | ✅ | ❌ | ❌ |
| Vytvoření účtu plavce | ❌ | ✅ | ❌ |
| Veřejná registrace | ❌ | ❌ | ❌ |
| Správa závodů a výsledků | ✅ | ✅ (svůj klub) | ❌ |
| Klubový dashboard | ✅ | ✅ (svůj klub) | ✅ (svůj klub) |
| Vlastní profil a výsledky | ✅ | ✅ | ✅ |

---

## 🏢 Oddělení klubů

Každý klub má vlastní dashboard a vlastní data. **Trenér klubu A nesmí vidět ani upravovat interní data klubu B.**

Klubová data: trenéři, plavci, závody, disciplíny závodů, registrace, výsledky, statistiky.

Přístup se **nikdy neurčuje podle jména trenéra ani názvu klubu**, ale podle skutečných databázových vazeb a filtrování podle `klub_id`.

```text
User
  -> Plavec
  -> Trener

Trener
  -> TreneriKlubu
       -> Klub

Plavec
  -> ClenstviKlubu
       -> Klub

Klub
  -> Zavod
  -> Trenink

Zavod
  -> DisciplinyZavodu
       -> CastZavodu
  -> Registrace
       -> Vysledek
```

Aplikace je soukromá, bez veřejné registrace. Její cílové části jsou:

- **Administrace** – správa klubů, trenérských účtů a globálních číselníků.
- **Klubová část** – samostatný dashboard, trenéři, plavci, závody, přihlášky a výsledky daného klubu.
- **Plavecká část** – vlastní profil a data plavce v jeho klubech.

Veřejné stránky a veřejné profily nejsou součástí aktuálně zvoleného soukromého
workflow.

---

## 🔐 Registrace a členství v klubu

Veřejná registrace není povolena. Účty a kluby zakládá administrátor; trenér
může vytvářet účty plavců pouze v klubech, ve kterých má aktivní působení.

Při vytvoření účtu plavce trenér nastaví dočasné heslo. V rámci jedné databázové
transakce vznikne uživatelský účet, profil plavce a aktivní členství v
zvoleném klubu. Plavec musí při prvním přihlášení dočasné heslo změnit, než
bude pokračovat do aplikace. Trenér vidí ve formuláři pouze své aktivní kluby.
Požadavky na dočasné heslo i validační chyby se zobrazují česky. Profil uživatele
zobrazuje jeho klubová členství a působení trenéra.

Předání uživatelského jména a dočasného hesla plavci probíhá mimo aplikaci;
hesla se neposílají e-mailem. Superuživatelům je dostupná vlastní stránka
**Správa aplikace** (`/sprava/`), která umožňuje založit klub, vytvořit
trenérský účet a přiřadit trenéra ke klubu. Přihlašovací údaje trenéra se
předávají mimo aplikaci.

Členství je samostatný model `ClenstviKlubu`, aby se zachovala historie
působení plavce v klubech. Aktuální model eviduje aktivní a ukončené členství.
Pozvánky nejsou součástí aktuálního modelu ani implementace; případně se
doplní později, pokud je budeme potřebovat.

```text
Administrátor vytvoří klub a účet trenéra
  -> přiřadí trenéra ke klubu
  -> trenér vytvoří účet plavce a nastaví dočasné heslo
  -> vznikne aktivní členství plavce v klubu
  -> plavec se poprvé přihlásí a změní si heslo
```

---

## 🏆 Závody

Trenér při vytváření závodu vyplní:

- název, datum, čas začátku, čas konce (nebo předpokládanou délku),
- místo a typ bazénu (25 m / 50 m),
- popis nebo poznámku,
- disciplíny závodu.

Závod patří klubu a eviduje trenéra, který ho vytvořil.

### Stav závodu
Stav se určuje **automaticky podle data a času**, neukládá se ručně:

| Stav | Význam | Co lze dělat |
|---|---|---|
| **Nadcházející** | závod ještě nezačal | detail, přihlášení plavců |
| **Probíhající** | závod začal, ještě neskončil | detail, výsledky zatím nelze zadávat |
| **Ukončený** | závod skončil | zadání / úprava a zobrazení výsledků |

> Výsledky lze zapisovat až po skončení závodu. Pro zadání starších závodů bude možnost „závod již proběhl“, ale ta nesmí umožnit zápis výsledků u budoucího závodu.

---

## 🏊 Disciplíny

Databáze obsahuje **katalog všech závodních disciplín**. Trenér je při vytváření závodu nevytváří znovu, pouze vybere, které se v daném závodě plavou.

- **Individuální:** 50 / 100 / 200 / 400 / 800 / 1500 m volný způsob, 50 / 100 / 200 m znak, prsa a motýlek, 200 / 400 m polohový závod
- **Štafety:** 4 × 50 m a 4 × 100 m volný způsob, polohové štafety, mužské / ženské / smíšené

Model `Disciplina`: kód, název, délka, styl (stabilní interní hodnota,
např. `volny_zpusob`; český název jen pro zobrazení), typ (individuální /
štafeta), aktivní.

Osobní pohlaví a soutěžní kategorie jsou odlišné údaje. U plavce a trenéra se
eviduje osobní údaj `pohlavi`; u konkrétní disciplíny závodu se eviduje
volitelná `kategorie_pohlavi` (`muz`, `zena`, `smiseny`, `otevrena`). Věk se řeší
samostatnou entitou `VekovaKategorie`, která se přiřazuje k disciplíně
konkrétního závodu.

Konkrétní závod má vlastní výběr disciplín přes vazbu:

```text
Zavod -> DisciplinyZavodu -> Disciplina
```

`DisciplinyZavodu` obsahuje pořadí, číslo disciplíny, plánovaný začátek,
pohlavní kategorii a povinnou věkovou kategorii. Pro disciplínu bez věkového
omezení se použije explicitní kategorie „Bez věkového omezení“.

Každá disciplína závodu může mít jednu nebo více částí přes `CastZavodu`:
rozplavbu, semifinále nebo finále. Tím lze zaznamenat výsledek plavce nebo
štafety v jednotlivých částech závodu.

Ve formuláři závodu bude: výběr jednotlivých disciplín, **Vybrat vše**, **Zrušit vše**, **Vybrat individuální**, **Vybrat štafety**.

---

## 📝 Registrace a výsledky

Registrace na závod **není** výsledek – jsou to dvě oddělené věci.

**Registrace:** disciplína závodu, buď plavec, nebo štafeta, stav
(`přihlášen` / `odhlášen` / `nenastoupil`), trenér, který ji vytvořil, datum
vytvoření a úpravy. Registrace musí obsahovat právě jednoho účastníka:
`plavec_id` nebo `stafeta_id`. Stejný účastník může být do stejné disciplíny
přihlášen pouze jednou.

**Štafeta:** patří ke klubu a závodu a obsahuje uspořádaný seznam plavců
v entitě `ClenStafety`. Počet členů a jejich způsobilost se kontrolují podle
typu štafety.

**Výsledek:** registrace, část závodu, dráha, stav (`platný` / `nedokončil` /
`diskvalifikován` / `bez výsledku`), čas, umístění, body, poznámka, trenér,
který výsledek zadal, a datum poslední úpravy. Jedna registrace může mít
samostatný výsledek v rozplavbě, semifinále i finále.

**Čas** se ukládá jako počet setin sekundy (`1:04.37` → `6437`) a při zobrazení se formátuje zpět. **Umístění** může aplikace dopočítat podle časů v disciplíně; trenér ho může ručně opravit (shodný čas, diskvalifikace, oficiální výsledky).

---

## 🧩 Datový model

```mermaid
erDiagram
    USER ||--o| PLAVEC : má
    USER ||--o| TRENER : má
    STAT ||--o{ MESTO : obsahuje
    MESTO ||--o{ KLUB : obsahuje
    STAT ||--o{ PLAVEC : je_z
    STAT ||--o{ TRENER : je_z
    TRENER ||--o{ TRENERI_KLUBU : působí
    KLUB ||--o{ TRENERI_KLUBU : má
    KLUB ||--o{ CLENSTVI_KLUBU : má
    PLAVEC ||--o{ CLENSTVI_KLUBU : má
    KLUB ||--o{ ZAVOD : pořádá
    TRENER ||--o{ ZAVOD : vytvořil
    ZAVOD ||--o{ DISCIPLINY_ZAVODU : obsahuje
    DISCIPLINA ||--o{ DISCIPLINY_ZAVODU : je_v
    VEKOVA_KATEGORIE ||--o{ DISCIPLINY_ZAVODU : určuje
    DISCIPLINY_ZAVODU ||--o{ CAST_ZAVODU : má
    DISCIPLINY_ZAVODU ||--o{ REGISTRACE : má
    PLAVEC ||--o{ REGISTRACE : podává
    STAFETA ||--o{ REGISTRACE : podává
    STAFETA ||--o{ CLEN_STAFETY : obsahuje
    PLAVEC ||--o{ CLEN_STAFETY : je_členem
    CAST_ZAVODU ||--o{ VYSLEDEK : obsahuje
    REGISTRACE ||--o{ VYSLEDEK : má
    KLUB ||--o{ STAFETA : sestavuje
    ZAVOD ||--o{ STAFETA : používá
    USER ||--o| PROFIL_UCTU : má
    KLUB ||--o{ TRENINK : pořádá
    TRENINK ||--o{ DOCHAZKA : eviduje
    PLAVEC ||--o{ DOCHAZKA : má
```

Diagram znázorňuje aktuální Django model. Přístupová pravidla a některé
meziklubové kontroly se musí vynucovat také v aplikační logice a testech.

---

## 📊 Dashboardy

Následující dashboardy jsou cílové funkce. Staré obrazovky prototypu se budou
postupně nahrazovat; kompletní nové dashboardy zatím nejsou hotové.

### Trenér
Vidí pouze kluby, ve kterých má aktivní působení: přehled klubu, trenéry,
plavce a členství, závody rozdělené na nadcházející / probíhající / ukončené,
plánování tréninků, vytváření závodů, přihlašování plavců, **hromadné zadávání
výsledků v tabulce** a klubové statistiky.

### Plavec
Vidí své osobní údaje, aktivní i historická členství, závody, výsledky,
historii časů podle disciplín, **osobní rekordy**, umístění a body a plán
tréninků ve svých klubech.

### Administrátor
Spravuje kluby a účty trenérů, přiřazuje trenéry ke klubům a má přístup k
celému systému.

---

## 🏋️‍♂️ Tréninky

Plánování tréninků patří do hlavního rozsahu aplikace. Trenér bude moci ve
svém klubu vytvořit a upravovat trénink s místem (například bazénem), datem a
časem, popisem a plánem tréninkových sérií a vzdáleností. Trenér i plavci
uvidí plánované tréninky v rámci svých klubových oprávnění. Evidence docházky
se v této fázi nezavádí.

---

## 🔒 Bezpečnostní a validační pravidla

- Veřejná registrace není povolena; účty trenérů vytváří administrátor a účty
  plavců trenéři v rámci svých klubů.
- Přístup ke klubovým datům se řídí databázovým přiřazením, nikoli ID v URL,
  jménem trenéra nebo názvem klubu.
- Každý klubový dotaz musí být filtrován podle klubu, ke kterému má přihlášený
  uživatel oprávnění.
- Trenér spravuje pouze kluby, ve kterých má aktivní působení.
- Přihlásit lze pouze plavce s aktivním členstvím v klubu závodu.
- Výsledky může zadávat pouze oprávněný trenér; zápis až po skončení závodu
  se musí vynutit aplikační logikou.
- Registrace obsahuje právě jednoho účastníka: plavce nebo štafetu.
- Disciplína musí patřit ke konkrétnímu závodu; registrace i výsledek mají
  databázové unikátní omezení.
- Čas se ukládá v nezáporných setinách sekundy; umístění a body mají validované
  rozsahy.
- Konec závodu, členství a působení trenéra musí následovat po jejich začátku.
- Model obsahuje omezení pořadí intervalů, ale nepřekrývání aktivních členství
  a působení je nutné doplnit aplikační kontrolou a testy.
- Oprávnění mezi kluby musí být pokryta testy povoleného i zakázaného přístupu.

---

## ✅ Stav projektu

**Hotové technické základy:**

- nové Django modely odpovídají soukromému klubovému workflow,
- modely podporují profily plavce a trenéra, více klubových působení trenéra
  a historická členství plavců,
- závody, disciplíny závodu, části závodu, registrace, štafety, výsledky,
  tréninky a docházka mají připravené modely,
- věková kategorie disciplíny závodu je povinná; pro neomezený věk existuje
  explicitní kategorie,
- migrace byly aplikovány a ověřeny v MariaDB,
- projekt lze spustit přes Docker Compose s Django a MariaDB,
- základní soukromý tok vytvoření účtu plavce trenérem a vynucení změny
  dočasného hesla má testy.
- superuživatel má vlastní stránku pro vytvoření klubu, trenérského účtu a
  přiřazení trenéra ke klubu.
- trenér má úvodní přehled s počtem aktivních klubů a aktivních plavců v každém
  přiřazeném klubu; domovská stránka ho směruje na tento přehled.

**Aktuální stav aplikace:** původní stránky a část původní logiky jsou stále
prototyp. Dokud nebudou nahrazeny, staré seznamy a akce jsou dostupné pouze
superuživateli; běžné účty používají nové role-specific stránky. Oddělené
dashboardy jsou rozpracované: administrátor má správu aplikace a trenérský
přehled; nový plavecký dashboard a úplná náhrada prototypových stránek ještě
čekají. Klubovou izolaci napříč všemi novými pohledy, závodní workflow a
kompletní nové UI je potřeba dále implementovat a testovat.
Nová aplikační logika zatím nebyla samostatně ověřena proti MariaDB; automatické
testy běží na SQLite.

---

## 🗺️ Roadmapa

- [x] 1. Přepracovat cílový datový model v Django
- [x] 2. Připravit MariaDB, Docker Compose a aplikovat databázové migrace
- [x] 3. Připravit model klubů, trenérských působení, členství a závodních dat
- [x] 4. Vytvořit základní soukromý tok založení účtu plavce trenérem
- [x] 5. Připravit administrátorskou stránku pro kluby, účty trenérů a přiřazení
- [ ] 6. Nahradit prototyp novými oddělenými dashboardy
- [ ] 7. Vynutit a otestovat izolaci dat mezi kluby ve všech pohledech
- [ ] 8. Připravit katalog disciplín a formulář vytvoření závodu
- [ ] 9. Přidat přihlašování plavců a sestavování štafet
- [ ] 10. Přidat výsledky podle částí závodu a pravidla jejich zadávání
- [ ] 11. Přidat plánování tréninků, jejich obsahu a klubového rozvrhu
- [ ] 12. Vytvořit dashboard plavce, historii výkonů a osobní rekordy
- [ ] 13. Doplnit testy oprávnění, klubových intervalů a závodního workflow
- [ ] 14. Dokončit validace, přístupnost a responzivní UI
- [ ] 15. Připravit produkční konfiguraci a nasazení

### 🚀 Budoucí rozšíření

- pozvánky plavcům (pokud nahradí nebo doplní vytváření účtů trenérem),
- evidence docházky na trénincích
- notifikace
- chat mezi trenérem a plavcem

---

## 📂 Struktura projektu

```text
SwimPace/
├── .dockerignore
├── .env.example
├── Dockerfile
├── compose.yaml
├── manage.py
├── plavecke_zavody/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── requirements.txt
└── zavody/
    ├── models.py
    ├── forms.py
    ├── middleware.py
    ├── admin.py
    ├── views.py
    ├── tests.py
    ├── migrations/
    │   ├── 0001_initial_private_club_model.py
    │   └── 0002_require_vekova_kategorie.py
    └── templates/
        ├── base.html
        └── zavody/
            ├── admin_management.html
            ├── create_swimmer.html
            └── change_password.html
```

V adresáři šablon jsou také starší stránky prototypu; budou postupně
nahrazeny novým klubovým rozhraním.

---

## 💻 Spuštění projektu

### Docker Compose (Django + MariaDB)

Vyžaduje Docker Engine a Docker Compose plugin. Nejdříve vytvořte lokální
konfiguraci prostředí a nastavte vlastní tajné hodnoty:

```bash
cp .env.example .env
nano .env
```

Změňte `DJANGO_SECRET_KEY`, `MARIADB_PASSWORD` a `MARIADB_ROOT_PASSWORD`.
Soubor `.env` se do Gitu neukládá.

Spuštění a sestavení:

```bash
docker compose up -d --build
```

Na systémech, kde uživatel nemá oprávnění k Docker socketu, použijte
`sudo docker compose` místo `docker compose`.
Aplikace bude dostupná na `http://localhost:8000`. Při startu se automaticky
aplikují Django migrace.

Vytvoření administrátorského účtu:

```bash
docker compose exec web python manage.py createsuperuser
```

Příkazy Dockeru lze předřadit `sudo`, pokud aktuální uživatel nemá přístup k
Docker socketu. Stav migrací zkontrolujete příkazem
`docker compose exec web python manage.py showmigrations zavody`.

Zastavení aplikace bez odstranění databázových dat:

```bash
docker compose down
```

Data MariaDB jsou uložena v pojmenovaném Docker volume `mariadb_data`.
Nepoužívejte `docker compose down -v`, pokud chcete data zachovat.

### Místní vývoj bez Dockeru

```bash
git clone https://github.com/pitrosek/SwimPace.git
cd SwimPace

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt

python manage.py migrate
python manage.py runserver
```

Virtuální prostředí `.venv` se na GitHub nahrávat nemá – na každém počítači se vytvoří znovu.

Uložení změn:

```bash
git add .
git commit -m "Popis změn"
git push
```

---

## 🎓 Závěrečný školní projekt

Tato aplikace je vytvářena jako závěrečný školní projekt.
