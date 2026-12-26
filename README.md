# Sanki ’90

*Sanki ’90 is a small first-person sledding game set in a Polish housing estate in the 1990s. It runs in the browser from a single HTML file, in Polish and English. Documentation is in Polish. Code is MIT, assets are CC BY 4.0.*

Prosta gra z widoku pierwszej osoby: zimowe osiedle z lat 90., górka i drewniane sanki. Wchodzisz na górę, wybierasz miejsce i rozpęd, a punkty dostajesz za prędkość i dystans.

![Menu gry](Gra/ujecia/menu.jpg)

## Jak zagrać

Otwórz `Gra/na_sanki.html` w przeglądarce. To jeden plik, działa bez internetu i bez serwera.

| Klawisz | Pieszo | Na sankach |
| --- | --- | --- |
| W | idziesz | odpychasz się nogami, a na brzuchu rękami |
| A D | idziesz w bok | skręcasz |
| S | cofasz się | hamujesz nogami, a na brzuchu czubkami butów |
| Shift | biegniesz | |
| Spacja | wskakujesz na sanki na siedząco | |
| E | rzucasz się na sanki na brzuch, głową do przodu | |
| Q | kładziesz się i robisz orzełka, ślad zostaje na śniegu | |
| G | głaszczesz psa, kolejne wciśnięcie zmienia pieszczotę, W wstajesz | |
| F lub lewy przycisk myszy | trzymasz: lepi śnieżkę obiema rękami, puszczasz: rzuca prawą | |
| Esc | pauza | pauza |

W pauzie ustawia się głośność, czułość myszy i odwróconą mysz (patrzenie góra–dół na odwrót).

Po osiedlu biega pies. Gdy zobaczy chłopca, przybiega, idzie razem z nim, siada, gdy ten stoi, ściga sanki i szczeka na auto. Model i skrypt Blendera są w `Pies`, a ruch i zachowanie w `Gra/src/pies.js`.

Psa można pogłaskać: podchodzi i siada, a chłopiec kuca, głaszcze go po głowie i drapie za uszami. Na koniec pies kładzie się na plecach i nadstawia brzuch. Kod: `Gra/src/glaskanie.js`.

Śnieżką można rzucić we wszystko. Pies podskakuje i kłapie zębami, ale nigdy jej nie łapie, a trafiony otrzepuje futro ze śniegu, w trafionym oknie zapala się światło i sąsiad krzyczy, a jadący Fiat staje i trąbi. Kod: `Gra/src/sniezki.js`.

Do wyniku dochodzą punkty za styl (`Gra/src/styl.js`): długość skoku, przejazd tuż obok drzewa, latarni albo auta („O włos!”) i 20% premii za zjazd na brzuchu. W części okien stoją choinki, każda inna: kolorowe albo z samymi żółtymi lampkami, niektóre migają (`Gra/src/choinki.js`).

Górka ma nieco ponad 4 metry i płaski wierzch na rozbieg. Wyjeżdżony tor prowadzi z niego do małej skoczni na dole (`Gra/src/skocznia.js`).

Teren ma około 130 na 90 metrów: na zachód i południe ciągnie się aż pod sąsiednie bloki. Podwórko dookoła górki powstaje w Blenderze (`Gra/narzedzia/podworko.py`), a granice i przeszkody są w `Gra/src/fizyka.js`.

Uważaj na drodze: co jakiś czas przejeżdża tamtędy zielony Fiat 125p. Prowadzi go pan z osiedla, który kiedy indziej chodzi na spacer, pali papierosa i pokasłuje. Trafiony śnieżką krzyczy i wygraża pięścią, burczy, gdy stanie się mu na drodze, a zza kierownicy wrzeszczy, gdy blokuje się przejazd (`Gra/src/kabina.js`, `Gra/src/spacer.js`, model w `Pan`).

![Fiat na osiedlowej drodze](Gra/ujecia/auto_jedzie.jpg)

Gra jest po polsku i po angielsku. Język przełącza się w prawym górnym rogu menu i pauzy, a adres z `?lang=en` albo `?lang=pl` otwiera ją od razu w wybranym. Teksty są w `Gra/src/jezyk.js`. Głosy na osiedlu zostają polskie, po angielsku są tylko napisy.

### Ręce

Palce mają własny szkielet i cały czas lekko pracują, a nadgarstek zostaje w tyle za ruchem przedramienia. Gdy ręce są wolne, chłopiec sam z siebie chucha w rękawiczki, zaciera je, łapie płatek śniegu, poprawia czapkę albo ściągacz i wyciera nos. Inne gesty wynikają z sytuacji: otrzepuje się po upadku i orzełku, przeciera oczy zasypane śniegiem, macha mamie i przechodniowi, pokazuje fajerwerki, kręci palcem na stromy stok, a po dobrym zjeździe podnosi pięść (`Gra/src/gesty.js`).

### Jabłuszko

W menu i w pauzie wybiera się, na czym się zjeżdża: na sankach, na jabłuszku albo na nartosankach. Jabłuszko to plastikowy ślizg z rączką. Jabłuszko niesie się w ręce, zamiast ciągnąć na sznurku, a w zjeździe trzyma się je oburącz za rączkę i skręca ciałem. Liczy się rozbieg: na siedząco można tylko ruszyć z miejsca piętami. Słabiej trzyma się toru, więc na zakrętach je zarzuca. Na lodzie Górki Wieloryb skręt nie kończy się upadkiem: jabłuszko zaczyna się kręcić wokół własnej osi i sunie dalej. Zjazdy na jabłuszku nie trafiają do rekordów ani duchów. Zjazdu na brzuchu na nim nie ma (`Gra/src/jabluszko.js`).

### Nartosanki

Trzeci wybór w menu i w pauzie: czerwone nartosanki z kierownicą. Ciągnie się je na sznurku przywiązanym do przedniej narty. W zjeździe obie ręce trzymają kierownicę, która skręca razem z przednią nartą, a stopy stoją na podnóżkach. Odpychanie i hamowanie jest nogami. Skręcają zwinniej niż sanki, ale na lodzie Górki Wieloryb ostry skręt tak samo kończy się upadkiem. Zjazdy na nartosankach nie trafiają do rekordów ani duchów, nie ma też na nich zjazdu na brzuchu (`Gra/src/nartosanki.js`).

### Dźwięki

W pauzie jest przycisk „Dźwięki”: głośność i osobne wyłączniki rozmów, fajerwerków, psa, aut, odgłosów osiedla i oddechu.

### Górka Wieloryb

W menu nad przyciskiem „Na górkę” wybiera się mapę: Górka pod blokiem albo Górka Wieloryb. Ta druga to dużo większa góra z długim, łagodnym stokiem i torem lodowym na środku. Prosto po lodzie sanki przekraczają 80 km/h, ale wystarczy chwilę dłużej przytrzymać skręt i chłopiec ląduje na tafli. Pieszo też nie da się po nim wejść: chłopiec wywraca się i zjeżdża w dół. Boki stoku są ze zwykłego śniegu, z małą skocznią. Na tej górce nie ma na razie rekordów ani duchów.

Druga mapa to osobny plik `Gra/na_sanki2.html`, który musi leżeć obok pierwszego. Teren i osiedle powstają w Blenderze (`Gorka2/blender`), rozstawienie w grze opisuje `Gra/src/mapa2.js`.

### Rekordy

Po pierwszym zjeździe gra pyta o nick i zapisuje wynik na wspólnej liście. Każdy gracz ma na niej jeden, najlepszy wynik. Nick można zmienić w pauzie, a całą listę otwiera przycisk „Rekordy” w menu. Gra otwarta z dysku albo bez połączenia pokazuje tylko wyniki z tej przeglądarki (`Gra/src/rekordy.js`).

### Duchy

Obok ciebie jadą półprzezroczyste sanki innych graczy, nagraną trasą ich najlepszego zjazdu. Gra sama wybiera rywala tuż nad twoim wynikiem i najlepszego gracza z tych, którzy ruszali w pobliżu. Prowadzący ściga się ze swoim najlepszym zjazdem. W „Rekordach” (w menu i w pauzie) można wybrać nick rywala, a jego duch czeka wtedy na swoim starcie. Duchy wyłącza się w pauzie (`Gra/src/duchy.js`).

### Bałwan i znajdźki

Za skocznią, tuż obok toru, stoi bałwan. Da się w niego wjechać: rozsypuje się, sanki zwalniają, a za trafienie jest 250 punktów. Nikt go nie odbudowuje, wraca dopiero po ponownym wczytaniu strony.

W śniegu leży osiem kapsli i czerwony resorak, które co chwilę błyskają. Wejdź na znajdźkę, a zobaczysz ją z bliska. Możesz ją obracać, schować do kieszeni albo wyrzucić, a wtedy zostaje tam, gdzie upadła. Do kieszeni zagląda się klawiszem `K` albo z pauzy. Zawartość pamięta przeglądarka.

### Fajerwerki

Przed sylwestrem ktoś już strzela. Co minutę lub dwie zza któregoś bloku leci raca: najpierw słychać gwizd, potem błysk na niebie, a huk dolatuje chwilę później. Wybuch oświetla śnieg i ściany bloków.

### Pad

Podłącz pada do komputera i wciśnij na nim dowolny guzik: gra go wykryje, a podpowiedzi zmienią się na nazwy jego guzików (Xbox, PlayStation, Nintendo). Klawiatura i mysz działają dalej, można je mieszać w każdej chwili. Kod: `Gra/src/pad.js`.

| Pad (Xbox / PlayStation) | Pieszo | Na sankach |
| --- | --- | --- |
| Lewa gałka lub krzyżak | idziesz | skręcasz |
| Prawa gałka | rozglądasz się | rozglądasz się |
| LT / L2 | trzymasz: biegniesz (także LB / L1 albo wciśnięcie lewej gałki) | hamujesz |
| A / ✕ | wskakujesz na sanki na siedząco | odpychasz się |
| X / □ | rzucasz się na sanki na brzuch | |
| Y / △ | robisz orzełka | |
| B / ○ | głaszczesz psa, kolejne wciśnięcie zmienia pieszczotę | hamujesz |
| RT / R2 | trzymasz: lepisz śnieżkę, puszczasz: rzucasz | odpychasz się |
| View / Create | zaglądasz do kieszeni | |
| Menu / Options | pauza | pauza |

Menu, pauzę i wyniki też obsługuje pad: gałka albo krzyżak wybiera, A zatwierdza, B wraca. Tylko nick trzeba wpisać z klawiatury. Odłączenie pada w trakcie gry włącza pauzę. Jeśli przeglądarka nie włączy dźwięku od samego pada, wystarczy raz kliknąć albo nacisnąć klawisz.

### Na telefonie

Gra zawsze ustawia się w poziomie. Lewy kciuk chodzi, a po wypchnięciu gałki poza okrąg biegnie. Na sankach skręca. Prawy kciuk rozgląda się i obsługuje przyciski: wskok na siedząco, wskok na brzuch, orzełka, głaskanie psa (gdy jest blisko), odpychanie, hamowanie i pauzę.

## Co jest w środku

- `Gra` – gra: kod (`src`), tekstury i modele (`dane`), dźwięki (`dzwieki`), narzędzia i skrypty Blendera
- `Osiedle` – scena 3D osiedla, z której korzysta gra (`osiedle.html` to sama scena do obejrzenia)
- `Gorka2` – teren i osiedle Górki Wieloryb (skrypty Blendera i wypalone dane)
- `Dlonie` – model dłoni chłopca w rękawiczkach
- `Sanie` – model sanek
- `Jabluszko` – model jabłuszka, plastikowego ślizgu, oraz jego eksport do gry (`eksport_gry.py`). Tekstury są w pliku `.blend`, a jako PNG tworzy je `buduj_jabluszko.bat`
- `Nartosanki` – model nartosanek z kierownicą oraz jego eksport do gry (`eksport_gry.py`, potem `Gra/narzedzia/nartosanki_atlas.py`)
- `Pan` – model pana z osiedla
- `Serwer` – API wspólnych rekordów

## Budowanie

Gotową grę można uruchomić bez budowania. Repozytorium waży kilkaset MB, bo są w nim modele Blendera. Do samego czytania kodu wystarczy `git clone --depth 1`.

Potrzebny jest Node.js, a do przebudowy modeli także Blender 5.3.

```
cd Osiedle
npm install
cd ../Gra
node pakuj.mjs
```

Górkę Wieloryb składa `node pakuj.mjs --gorka=2`.

Do pliku gry idą odchudzone kopie z `Gra/dane/lekkie` i `Gra/dzwieki/lekkie`. Po zmianie sceny, modeli, tekstur albo dźwięków trzeba je odświeżyć: `python narzedzia/odchudz.py` (scena obu górek) i `python narzedzia/odchudz_reszta.py obrazy modele dzwieki`.

Gra ma trzy poziomy grafiki (`Gra/src/jakosc.js`): przy starcie mierzy kartę i sama wybiera, a w pauzie można ustawić własny. Najcięższe shadery (droga, skocznia, lakier aut) kompilują się w tle, już po pokazaniu menu.

Na Windowsie to samo robi `Gra/buduj_gre.bat`. Z parametrem `modele` eksportuje też modele z Blendera, a z parametrem `dzwieki` dogenerowuje brakujące dźwięki w ElevenLabs. Klucz podaje się wtedy w zmiennej `ELEVENLABS_API_KEY` albo w osobnym pliku. Nie zapisuj go w repozytorium.

## Serwer rekordów

`Serwer/rekordy.py` to małe API z bazą SQLite. Potrzebuje tylko Pythona 3.8 lub nowszego. Na serwerze instaluje je `sh instaluj.sh`, uruchomione jako root w folderze z plikami z `Serwer`. Potem `python3 nginx_wpis.py twoja-domena.pl` dopisuje przekierowanie do nginx, z kopią i sprawdzeniem konfiguracji.

```
python3 /opt/sanki90-rekordy/rekordy.py lista          # najlepsze wyniki
python3 /opt/sanki90-rekordy/rekordy.py usun NICK      # usuwa wpis
python3 /opt/sanki90-rekordy/rekordy.py kopia PLIK     # kopia zapasowa bazy
```

Próba na własnym komputerze: `Gra/graj_lokalnie.bat` włącza lokalny serwer i otwiera grę z rekordami i duchami. To samo ręcznie (najpierw ustaw `REKORDY_DANE` na dowolny istniejący folder): `python Serwer/rekordy.py serwer --gra Gra/na_sanki.html`, potem otwórz http://127.0.0.1:8790. Testy: `python Serwer/test_rekordy.py`.

Serwer sam liczy punkty i odrzuca niemożliwe wyniki: dłuższe niż 95 m, szybsze niż 36 km/h, ze zbyt dużym stylem albo z trasą, której gra nie mogła nagrać (ponad 35 s jazdy albo szybki start z dala od górki). Zjazd odbywa się jednak w przeglądarce, więc uparty gracz może wysłać zmyślony. Taki wpis usuwa się poleceniem `usun`. Trasę ducha serwer przyjmuje tylko wtedy, gdy zgadza się z wynikiem. Odrzucone wyniki i zjazdy bez ducha trafiają do dziennika: `journalctl -u sanki90-rekordy`.

Serwer nie przyjmuje nicków z brzydkimi słowami, także zapisanych cyframi, z odstępami albo cyrylicą (`brzydki` w `Serwer/rekordy.py`). Jeśli taki nick jest już w bazie, gracze widzą zamiast niego „Gracz”. Po zmianie filtra uruchom na serwerze `sh instaluj.sh` jeszcze raz.

## Współpraca

Błędy i pomysły zgłaszaj w Issues, poprawki przez pull request. Szczegóły w [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencja

- Kod (JavaScript, Python, skrypty, HTML): [MIT](LICENSE).
- Modele, tekstury, rendery, zrzuty ekranu i dźwięki: [CC BY 4.0](LICENSE-ASSETS). Przy użyciu podaj: „Sanki ’90, wyzga” i link do repozytorium.
- Nazwa „Sanki ’90” i logo (`Gra/marka/logo*`) nie są objęte tymi licencjami. Własne przeróbki wydawaj pod inną nazwą i z innym logo.
- Cudze składniki (three.js, Montserrat) opisuje [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
