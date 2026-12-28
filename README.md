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
- plavci vidí své závody, časy, umístění a body,
- každý uživatel vidí pouze části aplikace odpovídající jeho účtu a klubovým vazbám,
- součástí je plánování tréninků, předběžné odpovědi plavců, skutečná docházka
  a statistiky závodních výsledků.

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
- může ukončit členství plavce ve svém klubu; účet ani historie závodů se
  nesmažou,
- nastaví plavci dočasné heslo, které si plavec při prvním přihlášení změní,
- vytváří závody pro svůj klub a přidává k nim disciplíny,
- přihlašuje plavce na disciplíny,
- po skončení závodu zadává a upravuje výsledky,
- sleduje statistiky a přehled klubu.

### 🏊‍♂️ Plavec
- účet a aktivní členství mu vytvoří trenér jeho klubu; veřejná registrace není povolena,
- při prvním přihlášení změní dočasné heslo,
- vidí svůj profil, závody a výsledky v rozsahu svých klubových členství,
- vidí své závody, časy, umístění a body,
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

Trenér může aktivní členství plavce ve svém klubu ukončit k dnešnímu dni.
Účet plavce, jeho výsledky a členství v jiných klubech zůstávají zachované;
plavec už ale z ukončeného členství nezíská přístup k datům tohoto klubu.

Trenér může také nahrát CSV se sloupci
`jmeno;prijmeni;rok_narozeni;pohlavi` a volitelnými sloupci
`uzivatelske_jmeno;email`. Import podporuje UTF-8, čárku nebo středník a
nejvýše 500 řádků. Před vytvořením účtů se zobrazí náhled a chyby jednotlivých
řádků; platné řádky lze vytvořit i tehdy, když jiné řádky obsahují chyby.
Uživatelská jména lze zadat nebo se vytvoří automaticky. Po potvrzení se
jednorázově stáhne CSV s uživatelskými jmény a náhodnými dočasnými hesly.
Náhled je svázán s trenérským účtem a aktivním klubovým oprávněním a vyprší
po 15 minutách. Hesla se neukládají do náhledu ani neposílají e-mailem.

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

Závod patří klubu a eviduje trenéra, který ho vytvořil. Oprávněný trenér může
závod upravit do jeho začátku; po startu se údaje závodu zamknou. Klub závodu
nelze při úpravě převést jinam.

### Stav závodu
Stav se určuje **automaticky podle data a času**, neukládá se ručně:

| Stav | Význam | Co lze dělat |
|---|---|---|
| **Nadcházející** | závod ještě nezačal | detail, úprava závodu, přihlášení plavců |
| **Probíhající** | závod začal, ještě neskončil | detail, výsledky zatím nelze zadávat; údaje závodu jsou uzamčené |
| **Ukončený** | závod skončil | zadání / úprava a zobrazení výsledků |

> Výsledky lze zapisovat až po skončení závodu. Pro zadání starších závodů bude možnost „závod již proběhl“, ale ta nesmí umožnit zápis výsledků u budoucího závodu.

---

## 🏊 Disciplíny

Databáze obsahuje **katalog závodních disciplín**. Administrátor spravuje
katalog v administraci; trenér při vytváření závodu disciplíny nevytváří znovu,
ale vybírá je z aktivních položek katalogu.

- **Individuální:** 50 / 100 / 200 / 400 / 800 / 1500 m volný způsob, 50 / 100 / 200 m znak, prsa a motýlek, 200 / 400 m polohový závod

Model `Disciplina`: kód, název, délka, styl (stabilní interní hodnota,
např. `volny_zpusob`; český název jen pro zobrazení), typ a aktivní stav.
Aktuálně používaný katalog obsahuje individuální disciplíny; štafetové
disciplíny budou součástí budoucího rozšíření.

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

Současný závodní workflow pracuje s finálovou částí individuálních disciplín.
Podpora více částí přes `CastZavodu` (rozplavby, semifinále a finále) a výsledků
štafet je plánována jako budoucí rozšíření.

Formulář závodu umožňuje vybrat disciplínu, věkovou kategorii, pohlavní
kategorii a pořadí; další řádky lze přidávat podle potřeby.

Počáteční katalog obsahuje 17 individuálních disciplín uvedených výše; štafety
zatím záměrně vynecháváme. Věkové kategorie jsou předvyplněné včetně hranic:
10 let, mladší žactvo 11–12, starší žactvo 13–14, mladší junioři 15–16,
starší junioři 17–18, dospělí/open od 19 let a masters po pětiletých skupinách
od 25 let. Věk se při přihlášení posuzuje podle kalendářního roku závodu. Jde
o výchozí katalog; konkrétní soutěž může mít kategorie upravené svým rozpisem.
Věk masters se překrývá s kategorií dospělých/open, protože organizátor volí
kategorii konkrétního závodu.

Po vytvoření závodu může trenér před jeho začátkem přihlašovat plavce do jeho
disciplín. Kontroluje se aktivní členství ve správném klubu a věková i pohlavní
kategorie; formulář zobrazuje pouze způsobilé plavce. U každé přihlášky může
trenér volitelně uvést číslo rozplavby a přihlášený čas. Po závodě se skutečný
výsledný čas ukládá odděleně a trenér v tabulce vidí oba časy. Do začátku závodu
lze upravit jeho základní údaje i seznam disciplín.
Disciplínu s přihláškami nebo výsledky nelze odstranit ani změnit její disciplínu
či věkovou/pohlavní kategorii; její pořadí a plánovaný začátek zůstávají
upravitelné. Pokud už jsou přihlášení plavci, nelze změnit kalendářní rok
závodu, podle kterého se určuje jejich věk.

Z dashboardu plavce lze otevřít detail závodu se všemi disciplínami a všemi
přihlášenými plavci. Detail tréninku zobrazuje trenéra, který jej vytvořil,
plán a seznam plavců, kteří účast potvrdili; po skončení ukazuje skutečný
průběh tréninku, přítomné plavce a vlastní docházku. Přístup k detailům je
omezen na plavce s aktivním členstvím v klubu dané akce.

---

## 📝 Registrace a výsledky

Registrace na závod **není** výsledek – jsou to dvě oddělené věci. Současný
workflow umožňuje trenérovi přihlašovat na disciplíny jednotlivé plavce.

**Registrace:** disciplína závodu, plavec, stav (`přihlášen` / `odhlášen` /
`nenastoupil`), trenér, který ji vytvořil, datum vytvoření a úpravy. Stejný
plavec může být do stejné disciplíny přihlášen pouze jednou. Trenér může
volitelně zadat číslo rozplavby a přihlášený čas.

**Výsledek:** pro individuální finálovou část se ukládá čas, umístění, body,
poznámka, trenér, který výsledek zadal, a datum poslední úpravy. Skutečný
výsledný čas je oddělený od přihlášeného času.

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
    TRENINK ||--o{ ODPOVED_UCASTI_TRENINKU : eviduje_odpovedi
    PLAVEC ||--o{ ODPOVED_UCASTI_TRENINKU : odpovida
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
plavce a členství. Může plánovat závody a tréninky ve svých aktivních klubech
a vidí jejich nadcházející termíny v dashboardu. Po otevření detailu tréninku
vidí plavce rozdělené na ty, kteří přijdou, nepřijdou a zatím neodpověděli.

### Plavec
Vidí svůj profil a nadcházející, probíhající i proběhlé závody a tréninky
v klubech, kde má aktivní členství. U nadcházejícího tréninku může odpovědět
„Přijdu“ nebo „Nepřijdu“ a před jeho začátkem odpověď změnit. U proběhlých
tréninků vidí trenérem zaznamenanou skutečnou účast a průběh. Po zveřejnění
výsledků vidí své časy, umístění a body; historie časů a osobní rekordy jsou
plánovaným budoucím rozšířením.

### Administrátor
Spravuje kluby a účty trenérů, přiřazuje trenéry ke klubům a má přístup k
celému systému.

---

## 🏋️‍♂️ Tréninky

Trenér může ve svém klubu vytvořit trénink s místem (například bazénem), datem
a časem, popisem a plánem tréninkových sérií a vzdáleností. Trenér i plavci
vidí nadcházející, probíhající i proběhlé tréninky v rámci svých klubových
oprávnění. Plavec může před začátkem odpovědět, zda přijde; trenér vidí
přehled kladných, záporných a nezodpovězených odpovědí. Po skončení trenér
zaznamená skutečný průběh a docházku, která je oddělená od předběžné odpovědi.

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
- Aktuální registrace obsahuje jednoho plavce; registrace štafet je budoucí
  rozšíření.
- Disciplína musí patřit ke konkrétnímu závodu; registrace i výsledek mají
  databázové unikátní omezení.
- Čas se ukládá v nezáporných setinách sekundy; umístění a body mají validované
  rozsahy.
- Konec závodu, členství a působení trenéra musí následovat po jejich začátku.
- Model obsahuje omezení pořadí intervalů a validace členství odmítá
  překrývající se období stejného plavce ve stejném klubu. Překryvy působení
  trenéra a ochrana před souběžným zápisem je ještě potřeba dořešit.
- Oprávnění mezi kluby musí být pokryta testy povoleného i zakázaného přístupu.

---

## ✅ Stav projektu

**Hotové technické základy:**

- nové Django modely odpovídají soukromému klubovému workflow,
- modely podporují profily plavce a trenéra, více klubových působení trenéra
  a historická členství plavců,
- závody, individuální disciplíny závodu, registrace plavců, finálové
  výsledky, tréninky a docházka mají připravené modely,
- věková kategorie disciplíny závodu je povinná; pro neomezený věk existuje
  explicitní kategorie,
- projekt lze spustit přes Docker Compose s Django a MariaDB,
- základní soukromý tok vytvoření účtu plavce trenérem a vynucení změny
  dočasného hesla má testy.
- trenér může hromadně připravit účty plavců z CSV s kontrolním náhledem a
  jednorázovým stažením přihlašovacích údajů.
- trenér může vytvářet závody a tréninky ve svých aktivních klubech; plánované
  termíny jsou viditelné v jeho dashboardu a v přehledu plavce jeho klubů.
- trenér může při vytváření závodu vybrat disciplíny a jejich věkové i pohlavní
  kategorie; seznam závodů zobrazuje vybrané disciplíny.
- trenér může do začátku upravovat závod ve svém aktivním klubu; disciplíny
  s přihláškami nebo výsledky jsou chráněné před odstraněním a změnou kategorie;
  při přihláškách se nemění ani kalendářní rok závodu.
- katalog obsahuje individuální disciplíny a věkové rozsahy včetně masters;
  štafety zatím nejsou zahrnuté.
- trenér může do závodu přihlašovat způsobilé plavce svého klubu před jeho
  začátkem a zadat výsledky po jeho skončení; zveřejněné výsledky vidí plavec.
- plavec může rozkliknout závod a zobrazit všechny jeho disciplíny a přihlášené
  plavce; v detailu tréninku vidí trenéra, potvrzené účastníky a po skončení
  zaznamenanou skutečnou docházku.
- plavec může u nadcházejícího tréninku uložit nebo změnit odpověď na účast;
  trenér vidí odpovědi v detailu tréninku oddělené podle stavu.
- závody a tréninky se v přehledech dělí na nadcházející, probíhající a
  proběhlé; trenér zapisuje skutečnou docházku a odplavaný průběh tréninku.
- superuživatel má vlastní stránku pro vytvoření klubu, trenérského účtu a
  přiřazení trenéra ke klubu.
- trenér má úvodní přehled s počtem aktivních klubů a aktivních plavců v každém
  přiřazeném klubu; domovská stránka ho směruje na tento přehled.

**Aktuální stav aplikace:** původní stránky a část původní logiky jsou stále
prototyp. Dokud nebudou nahrazeny, staré seznamy a akce jsou dostupné pouze
superuživateli; běžné účty používají nové role-specific stránky. Závodní
workflow podporuje individuální disciplíny, přihlášení plavců a výsledky
finálové části; štafety a vícekolové výsledky zůstávají dalším rozšířením.
Dashboardy rozlišují stav akcí podle času a zobrazují historii tréninků a
zveřejněné výsledky; profil plavce navíc odděluje odpovědi na skončené tréninky
od skutečné docházky zapsané trenérem. Úplná náhrada prototypových stránek a
důkladnější testy klubové izolace napříč všemi částmi aplikace jsou stále
potřeba.
Automatické testy lze spustit na SQLite i na MariaDB. Při posledním ověření
proti MariaDB prošlo všech tehdy existujících 66 testů; po něm byl přidán další
regresní test klubové izolace docházky. Migrace 0001–0006 jsou aplikované a
hlavní stránky závodu a tréninku byly ověřeny v prostředí určeném pro
předvádění projektu.

---

## 🗺️ Roadmapa

- [x] 1. Přepracovat cílový datový model v Django
- [x] 2. Připravit MariaDB, Docker Compose a aplikovat databázové migrace
- [x] 2a. Ověřit migrace a hlavní aplikační workflow proti MariaDB pro předvádění
- [x] 3. Připravit model klubů, trenérských působení, členství a závodních dat
- [x] 4. Vytvořit základní soukromý tok založení účtu plavce trenérem
- [x] 5. Připravit administrátorskou stránku pro kluby, účty trenérů a přiřazení
- [ ] 6. Nahradit prototyp novými oddělenými dashboardy
- [ ] 7. Vynutit a otestovat izolaci dat mezi kluby ve všech pohledech
- [x] 8. Napojit katalog disciplín a výběr disciplín na závod
- [x] 9a. Přidat individuální přihlašování plavců na disciplíny
- [x] 10a. Zadávat a zobrazovat výsledky finálové části závodu
- [x] 11. Přidat základní plánování tréninků, jejich obsahu a klubového rozvrhu
- [x] 12. Přidat odpovědi plavců na plánované tréninky
- [x] 13. Doplnit stavové přehledy, skutečnou docházku, její přehled v profilu
  plavce a historii tréninků
- [ ] 14. Doplnit testy oprávnění, klubových intervalů a závodního workflow
- [ ] 15. Dokončit validace, přístupnost a responzivní UI

### 🚀 Budoucí rozšíření

- historie závodních výkonů a osobní rekordy plavce,
- import programu závodu ze souboru (například rozpisu ČSPS): trenér nahraje
  soubor a aplikace z něj předvyplní program závodu, zejména disciplíny a jejich
  pořadí; konkrétní podporované formáty a rozsah importovaných údajů se určí
  až při budoucí implementaci,
- sestavování a přihlašování štafet, včetně ověření jejich složení,
- výsledky rozplaveb a semifinále individuálních disciplín a vícekolové
  výsledky štafet včetně jejich rozplaveb a finále,
- pozvánky plavcům (pokud nahradí nebo doplní vytváření účtů trenérem),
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
├── docs/
│   ├── main.tex
│   ├── chapters/
│   ├── figures/
│   └── image/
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
    ├── migrations/ (0001–0006)
    └── templates/
```

V adresáři šablon jsou také starší stránky prototypu; budou postupně
nahrazeny novým klubovým rozhraním.

### Dokumentace v LaTeXu

Zdrojový dokument je `docs/main.tex`. Text kapitol je rozdělen do souborů v
`docs/chapters/`, diagramy jsou v `docs/figures/` a obrázky titulní strany
v `docs/image/`. Dokument obsahuje vlastní schémata datového modelu a pracovních
postupů i snímky přihlašovací obrazovky a rozhraní všech tří rolí. Pro vytvoření
PDF spusťte pdfLaTeX dvakrát, aby se správně vygeneroval obsah a odkazy:

```bash
cd docs
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```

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

MariaDB je pro lokální databázové klienty dostupná na `127.0.0.1:3306`
(mapování lze změnit proměnnou `MARIADB_EXTERNAL_PORT`). V DBeaveru vytvořte
připojení MariaDB se serverem `127.0.0.1`, portem `3306`, databází
`MARIADB_DATABASE` a údaji `MARIADB_USER` / `MARIADB_PASSWORD` ze souboru
`.env`. Port je vystaven pouze na loopback rozhraní tohoto počítače.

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
