# AetherOS – TBC (to be continued)

AetherOS is actively developed. December 2026 commits on `main` and pull requests #4 through #9 continue work on this repository: #4, #5, #6, #7, and #9 are merged, and #8 is open. The pause recorded here applies only to the separate RSI idea (a self-improving system). That idea is parked and remains open. The notes below already conclude that RSI will become its own project.

---

## Deutsche Notizen

Stand der RSI-Notiz: 26.11.2026. Die RSI-Idee ist pausiert, nicht aufgegeben. AetherOS selbst wird weiterentwickelt.

## Warum Pause

Beim Grilling zur RSI-Idee (ein AetherOS, das sich selbst verbessert) blieb die zweite Frage offen. Ohne Antwort darauf wäre jeder Bau geraten, und ein System, das sich selbst umschreibt, ohne dass jemand prüfen kann, ob es besser wird, ist riskant. Erst lernen, dann bauen.

## Was schon entschieden ist

- **Was sich verbessern darf:** Prompts und Skills, dazu etwas Erfahrungswissen (Regeln, Strategie).
- **Was tabu bleibt:** der eigene Code und Modellgewichte.
- **Bauplan-Idee:** evolve-it als Verbesserungsschleife, scale-it für den Ausbau, oracle-first-exploration als Abschlussprüfung am fertig konfigurierten System.

## Die offene Frage

> AetherOS läuft seit einem Monat. Welche eine Zeile zeigt einem Skeptiker, dass es besser geworden ist?

Vorschlag aus dem Grilling: *"Von 30 Coding-Aufgaben mit versteckten Tests besteht es jetzt 21 statt 12."*
Die Skills oben sind Methoden. Sie brauchen diese Zahl als Maßstab und liefern sie nicht selbst.

## Noch nicht gefragt

1. Externes Erfolgssignal: Wer oder was bewertet, damit das System sich nicht selbst gute Noten gibt?
2. Was gibt es schon, und was wäre an AetherOS wirklich neu?
3. Grenzen: Zeit pro Woche, Budget, Hardware.
4. Sicherheit: Was darf das System nie selbst ändern, wo sitzt der Mensch in der Schleife?
5. Kleinstes MVP, das in 2 Wochen die Kernidee beweist oder widerlegt.

## Zum Lernen vorher (klein und ungefährlich)

Ein einzelner Skill, 10 bis 20 Testaufgaben, vorher zählen, eine Änderung machen, nachher zählen. Dabei zeigt sich im Kleinen alles, was im Großen schiefgehen kann: Auswendiglernen der Aufgaben, Verbesserung am Maßstab statt an der Leistung, Rollback.

## Verhältnis zum bestehenden Repo

Dieses Repository ist `paul1064/AetherOS` (öffentlich, angelegt 03.04.2026). Die ältere Notiz „letzter Push 06.04.2026“ ist überholt: im Dezember 2026 folgten weitere Commits auf `main` sowie die Pull Requests #4 bis #9 (#4, #5, #6, #7 und #9 gemerged, #8 offen). Gegenüber der RSI-Idee ist das bestehende AetherOS ein anderes Konzept unter demselben Namen: eine KI-Schicht für Linux mit systemd, Ollama, Podman, Hyprland, SQLite, ChromaDB und Btrfs, inklusive Meta-Agent und Self-Heal.

Vor dem Weitermachen klären: Ist die RSI-Idee eine Fortsetzung dieses Repos (dann wäre der Meta-Agent der Andockpunkt), oder ein neues Projekt, das einen eigenen Namen braucht?

**Urteil:** Die RSI-Idee wird ein eigenes Projekt – als kleiner Messaufbau neben `paul1064/ie-h`. Der Meta-Agent hier verteilt nur Jobs und ist kein Andockpunkt.

## Wiedereinstieg

Mit der offenen Frage oben anfangen. Erst wenn die Zeile steht, die fünf weiteren Fragen durchgehen und daraus `PLAN.md` schreiben, mit Urteil: bauen, kleiner bauen oder lassen.
