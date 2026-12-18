# Health-IT Radar

Ein KI-gestützter Nachrichten-Agent, der täglich Meldungen aus elf Fachquellen sammelt, mit einem Sprachmodell (Google Gemini) einordnet und als kompakten Bericht per E-Mail verschickt – in vier Rubriken: **Digital Health**, **KI in der Medizin**, **Gesundheitspolitik & Regulierung** und **Cyberangriffe & IT-Security**.

Das Projekt ist ein persönliches Lernprojekt im Rahmen meines Studiums der Medizinischen Informatik. Im Mittelpunkt steht nicht die Menge an Code, sondern die Frage, wie man ein Sprachmodell **kontrolliert und nachvollziehbar** in einen Arbeitsablauf einbindet.

## Beispiel (Auszug aus einem echten Bericht)

> ## 🛡️ Cyberangriffe & IT-Security
> **eLogbuch: Cyberkriminelle hatten Zugriffsmöglichkeit auf Daten** (★★★★)
> Bei einem Cyberangriff auf den Cloud-Dienstleister Ionos bestand potenziell eine Zugriffsmöglichkeit auf Daten des eLogbuchs der Ärztekammern und der Bundesärztekammer. …
> [Deutsches Ärzteblatt](https://www.aerzteblatt.de/news/elogbuch-cyberkriminelle-hatten-zugriffsmoglichkeit-auf-daten-7f6b434c-d34a-4bf9-b1ec-c7198bab1021)

## Ablauf

```mermaid
flowchart LR
    A[11 RSS-Feeds] --> B[Python: sammeln,<br/>Duplikate und<br/>Sammelmeldungen filtern]
    B --> C[Gemini: Kategorie,<br/>Wichtigkeit 1–5,<br/>Zusammenfassung]
    C --> D[Python: auswählen,<br/>sortieren, Links<br/>aus dem Feed einsetzen]
    D --> E[Bericht als<br/>Markdown-Datei]
    E --> F[E-Mail über Gmail]
    G[macOS launchd<br/>täglich 18:00] -.startet.-> A
```

Nur **ein** Schritt nutzt KI: die inhaltliche Einordnung. Sammeln, Filtern, Auswählen, Verlinken und Versenden erledigt deterministischer Python-Code.

## Designentscheidungen

| Entscheidung | Begründung |
| --- | --- |
| KI nur für die Einordnung, alles andere in Python | Der Ablauf bleibt vorhersehbar und prüfbar; das Modell entscheidet nicht, welche Quellen gelesen werden. |
| Links kommen aus dem Feed, nicht vom Modell | Das Modell kann keine Quellen erfinden. |
| Strukturierte Ausgabe mit Schema (Pydantic) | Kategorie muss einer von vier Werten sein, Wichtigkeit 1–5; ungültige Antworten werden abgelehnt. |
| Bewertungsskala mit festen Regeln im System-Prompt | z. B. Angriff auf eine Gesundheitseinrichtung mindestens ★4, Gerüchte höchstens ★2 – damit die Einordnung über Tage hinweg konsistent bleibt. |
| Zusammenfassung nur aus dem Feed-Text, ohne eigene Wertung | Reduziert das Risiko erfundener Fakten. |
| Duplikate und Tagesüberblicke werden im Code gefiltert | Regeln, die eindeutig prüfbar sind, gehören nicht in den Prompt. |
| Höchstens 2 Meldungen pro Quelle und Rubrik | Eine einzelne, sehr aktive Quelle soll den Bericht nicht dominieren. |
| Artikel in Paketen à 25, drei Modelle als Rückfallebene | Bei Überlastung (HTTP 503) wird automatisch das nächste Modell versucht; nicht bewertete Artikel werden beim nächsten Lauf wiederholt. |

## Sicherheit und Datenschutz

- API-Schlüssel und Mail-Zugangsdaten liegen nur in der lokalen Datei `.env` und werden nicht hochgeladen.
- Der Mailversand nutzt ein **Gmail-App-Passwort**, das jederzeit widerrufen werden kann – nicht das Kontopasswort.
- Verarbeitet werden ausschließlich **öffentlich zugängliche Nachrichten**. Für interne oder personenbezogene Daten wäre die kostenlose Gemini-API nicht geeignet, da die Nutzungsbedingungen eine Verwendung der Eingaben durch den Anbieter vorsehen können.

## Grenzen

- Bewertet werden nur Titel und Kurztext aus dem RSS-Feed, nicht der vollständige Artikel.
- Die Einordnung durch das Modell ist nicht fehlerfrei; der Bericht weist darauf hin, die Originalquelle zu prüfen.
- RSS-Feeds enthalten nur die neuesten Meldungen. Fällt ein Lauf aus (Rechner ausgeschaltet), können Artikel verloren gehen.
- Bei Überlastung springt ein kleineres Modell ein, das in einem Testlauf sichtbar schwächer eingeordnet hat.

## Evaluation

Um zu prüfen, wie zuverlässig die Einordnung ist, habe ich 40 Artikel selbst bewertet – Rubrik und Wichtigkeit 1–5, nur auf Basis von Titel und Kurztext, also mit denselben Informationen wie das Modell – und mit der Bewertung von Gemini verglichen (gleicher System-Prompt).

### Runde 1 (Dezember 2026, Modell: gemini-3.5-flash)

| Kennzahl | Ergebnis |
| --- | --- |
| Gleiche Rubrik | 34/40 (85 %) |
| Gleiche Entscheidung „kommt in den Bericht“ | 31/40 (78 %) |
| Präzision: Das Modell zeigt nur, was ich auch zeigen würde | 67 % |
| Vollständigkeit: Das Modell zeigt alles, was ich zeigen würde | 80 % |
| Wichtigkeit höchstens ±1 Stern (beidseitig relevante Artikel) | 15/20 (75 %) |
| Tendenz des Modells | +0,55 Sterne (großzügiger) |

Details: [`evaluation/ergebnis_runde1.md`](evaluation/ergebnis_runde1.md)

**Erkenntnisse**

- **Security** wurde zuverlässig erkannt: 14 von 14 Artikeln gleich eingeordnet.
- **Hauptursache der geringeren Präzision:** Allgemeine Sicherheitslücken (z. B. in PHP, Oracle, SonicWall) bewertete das Modell mit ★3, ich mit ★1. Das Modell folgte damit der Regel im Prompt – die Regel entsprach nicht meiner fachlichen Erwartung.
- **Lücke im Kategoriensystem:** Mehrere Meldungen (z. B. Teil-Krankschreibung, Selektivverträge) halte ich für Kliniken für wichtig, sie passten aber in keine der drei ursprünglichen Rubriken. In meiner Annotation habe ich sie als „irrelevant“, aber mit hoher Wichtigkeit markiert – ein Hinweis, dass auch die Bewertungsrichtlinie klarer sein muss.
- **Digital Health** kam in der Stichprobe nur dreimal vor – zu wenig für eine belastbare Aussage.
- Nicht jede Abweichung ist ein Modellfehler: Mit nur einer menschlichen Bewerterin lässt sich nicht messen, wie sehr sich auch Menschen untereinander uneinig wären.

**Anpassungen nach Runde 1**

- Neue Rubrik **Gesundheitspolitik & Regulierung**, bewusst eng definiert: Regeln mit direkter Auswirkung auf Abläufe, Dokumentation oder Abrechnung in Kliniken.
- Neue Regel: Sicherheitslücken in allgemeiner IT höchstens ★2 – außer bei Systemen, die in Kliniken verbreitet sind und bereits aktiv ausgenutzt werden (★3–4).
- Auswertung: Abweichungen bei der Wichtigkeit werden nur noch für Artikel gezählt, die beide Seiten als relevant einstufen.

### Runde 2 (geplant)

Mit neuen, noch nicht bewerteten Artikeln – damit der Prompt nicht auf die Testdaten aus Runde 1 hin optimiert wird. Ziel ist zu prüfen, ob die Anpassungen die Präzision verbessern, ohne die Vollständigkeit zu verschlechtern.

Die Testdaten selbst sind nicht im Repository enthalten, da sie Titel und Kurztexte fremder Artikel enthalten.

## Installation

Voraussetzungen: macOS, Python 3.10+, ein [Gemini-API-Schlüssel](https://aistudio.google.com) und für den Mailversand ein Gmail-Konto mit aktivierter Bestätigung in zwei Schritten.

```bash
git clone https://github.com/<dein-benutzername>/health-it-radar.git
cd health-it-radar
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # danach .env mit eigenen Werten füllen
python agent.py             # einmaliger Lauf
python agent.py --test-mail # letzten Bericht testweise mailen
```

### Tägliche Ausführung

```bash
bash zeitplan_einrichten.sh
```

Das Skript richtet einen macOS-`launchd`-Auftrag ein (Standard: täglich 18:00 Uhr, Ausgaben in `log.txt`). Der Projektordner darf dafür nicht in *Dokumente*, *Schreibtisch* oder *Downloads* liegen, da macOS automatisch gestarteten Programmen dort den Zugriff verweigert.

### Evaluation wiederholen

```bash
python evaluation/eval_vorbereiten.py 2   # erzeugt evaluation/testdaten_runde2.csv
# Spalten meine_kategorie (d/k/p/s/i) und meine_wichtigkeit (1–5) ausfüllen
python evaluation/eval_auswerten.py 2     # erzeugt evaluation/ergebnis_runde2.md
```

## Projektstruktur

```
agent.py                    Agent: Feeds lesen, KI-Einordnung, Bericht, E-Mail
zeitplan_einrichten.sh      tägliche Ausführung per launchd einrichten
evaluation/
  eval_vorbereiten.py       Testartikel auswählen
  eval_auswerten.py         KI- und eigene Bewertung vergleichen
  ergebnis_runde1.md        Ergebnis der ersten Evaluationsrunde
requirements.txt            Python-Bibliotheken
.env.example                Vorlage für die Zugangsdaten
```

## Entstehung

Der Code wurde mit KI-Unterstützung (Claude, Anthropic) geschrieben. Konzept, Auswahl der Quellen, Bewertungsregeln, Fehleranalyse im Betrieb, Tests und Evaluation stammen von mir. Ich habe das Projekt genutzt, um die Bausteine eines LLM-gestützten Arbeitsablaufs – Prompt-Design, strukturierte Ausgaben, Fehlerbehandlung, Automatisierung und Bewertung – praktisch kennenzulernen.

**Autorin:** Gizem Peker Bösenberg
