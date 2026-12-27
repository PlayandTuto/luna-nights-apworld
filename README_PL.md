# Touhou Luna Nights w Archipelago

[English version](README.md)

Nieoficjalny świat i klient [Archipelago](https://archipelago.gg) do gry **Touhou Luna Nights**.

> **Beta.** Sprawdzone w prawdziwej grze, ale nie w każdej kombinacji opcji.
> [Zgłoś](../../issues), co działa, a co nie.

## Co jest losowane

| Itemy | Checki |
|---|---|
| Ślizg, podwójny skok, Grip Knife, Screw Knife (Progressive Ability) | Każda znajdźka na etapach od 1 do 5 |
| Karty skilli i kolorowe klucze | Bossowie i kryształy |
| HP, MP, Knife i Time Up | 15 śmietników: wrzuć pustą puszkę z automatu |
| Gold, EXP, klejnoty i przedmioty odnawiające jako wypełniacze | Opcjonalnie: 10 ulepszeń w sklepie Nitori |

Domyślnie to 58 checków, a z Extra Stage i sklepem do 76.

## Cele

| `goal` | Co trzeba zrobić |
|---|---|
| `flandre` | Pokonać Flandre |
| `extra_stage` | Pokonać Reimu na końcu Extra Stage |
| `main_bosses` | Pokonać bossów etapów od 1 do 4, Nitori i Flandre |
| `all_bosses` | To samo, a do tego Cirno i Reimu |

Extra Stage otwiera się po Flandre, jak w zwykłej grze. Ma checki tylko wtedy, gdy wymaga go cel.

## Losowi bossowie

`random_bosses` miesza Meiling, Marisę, Patchouli i Remilię, a z `with_cirno` także Cirno. Życie, ataki, obrażenia
i EXP dopasowują się do etapu, a muzyka do bossa. Nitori, Flandre i Reimu zawsze zostają na swoim miejscu.
We wstępie widać jeszcze oryginalnego bossa, podmiana następuje na początku walki.

## Instalacja

Potrzebujesz Windowsa, [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.4 lub nowszego
i własnej kopii Touhou Luna Nights na PC. Gra nie jest dołączona. Klient sprawdza plik exe i nie działa
z nieznanymi wersjami.

1. Pobierz `touhou_luna_nights.apworld` i `TouhouLunaNights.yaml` z [Releases](../../releases).
2. Kliknij dwa razy `touhou_luna_nights.apworld` i uruchom ponownie Archipelago Launcher.
3. Ustaw YAML po swojemu (co najmniej `name`), wrzuć go do folderu `Players` i kliknij **Generate**.
4. Wrzuć zip z folderu `output` na [archipelago.gg/uploads](https://archipelago.gg/uploads) i stwórz pokój.
5. Otwórz **Touhou Luna Nights Client** w launcherze i połącz się z pokojem.
6. Włącz grę, poczekaj na `Game: connected` i zacznij **Nową grę** na pustym slocie.

Ten zapis należy teraz do pokoju. Graj na nim zawsze z połączonym klientem. Inne zapisy pozostają nietknięte.

## Komendy klienta

| Komenda | Co robi |
|---|---|
| `/luna` | Pokazuje połączenie z grą |
| `/goal` | Pokazuje cel i postęp |
| `/goal send` | Zalicza cel ręcznie. Serwer może wtedy rozdać wszystkie Twoje pozostałe przedmioty |
| `/hint Progressive Ability` | Pyta serwer, gdzie jest przedmiot |
| `/hint_location Stage 1 - Boss` | Pyta serwer, co jest w danym miejscu |
| `/boss 2 patchouli`, `/boss off` | Zmienia bossa, do testów |
| `/deathlink` | Włącza i wyłącza DeathLink |

## Znane ograniczenia

- Pierwszy zegar od Nitori nie jest losowany. Time Upy liczą się dopiero, gdy go masz.
- Przy celu z kilkoma bossami liczy się miejsce, a nie postać.
- Po aktualizacji apworlda uruchom ponownie klienta i grę.
- Gdy inny gracz skończy, serwer może zabrać jego przedmioty z Twojego świata. Te checki są wtedy zaliczone,
  a znajdźki w tych miejscach nic nie dają.

## Budowanie

`python build.py` tworzy `touhou_luna_nights.apworld`.

## Podziękowania

- Team Ladybug, twórcy Touhou Luna Nights
- Zespół [Archipelago](https://github.com/ArchipelagoMW/Archipelago)

Touhou Project należy do Team Shanghai Alice (ZUN). To projekt fanowski, niezwiązany z nimi ani z twórcami i wydawcą
gry. Kod jest na [licencji MIT](LICENSE).
