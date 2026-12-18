# Evaluation Runde 1: KI-Bewertung vs. menschliche Bewertung

*Stand: 18.12.2026 · 40 Artikel · Modell(e): gespeicherte Modellantworten*

Vergleich der Einordnung durch Gemini (gleicher System-Prompt wie im Agenten) mit meiner eigenen Bewertung derselben Artikel.

## Kennzahlen

| Kennzahl | Ergebnis |
| --- | --- |
| Gleiche Kategorie | 34/40 (85 %) |
| Gleiche Entscheidung „kommt in den Bericht“ | 31/40 (78 %) |
| Präzision (KI zeigt nur, was ich auch zeigen würde) | 67 % |
| Vollständigkeit (KI zeigt alles, was ich zeigen würde) | 80 % |
| Wichtigkeit exakt gleich* | 6/20 (30 %) |
| Wichtigkeit höchstens ±1* | 15/20 (75 %) |
| Mittlere Abweichung Wichtigkeit* | 0.95 Sterne |
| Tendenz der KI* | +0.55 Sterne (großzügiger) |

*nur Artikel, die beide als relevant eingestuft haben

## Kategorien im Vergleich

Zeilen: meine Einordnung · Spalten: Einordnung der KI

| ich \ KI | Digital Health | KI Medizin | Politik | Security | irrelevant |
| --- | --- | --- | --- | --- | --- |
| **Digital Health** | 0 | 1 | 0 | 1 | 1 |
| **KI Medizin** | 0 | 4 | 0 | 0 | 1 |
| **Politik** | 0 | 0 | 0 | 0 | 0 |
| **Security** | 0 | 0 | 0 | 14 | 0 |
| **irrelevant** | 1 | 0 | 0 | 1 | 16 |

## Deutliche Abweichungen (11)

Andere Kategorie – oder bei beidseitig relevanten Artikeln: Wichtigkeit um 2 oder mehr Sterne verschieden.

| Artikel | ich | KI |
| --- | --- | --- |
| [(g+) KI und IT-Sicherheit: Der wahre Preis der jüngsten Cyberpanik](https://www.golem.de/news/ki-und-it-sicherheit-der-wahre-preis-der-juengsten-cyberpanik-2612-216366.html) | irrelevant, 1 | Security, 2 |
| [Epic’s Amended Complaint Details Alleged Scheme to Sell Patient Records](https://www.hipaajournal.com/epic-systems-amended-complaint-patient-privacy-lawsuit/) | Digital Health, 3 | Security, 4 |
| [Emotionally and interactionally adaptive real-time voice virtual patients for clinical communication training](https://www.nature.com/articles/s41746-026-03718-8) | Digital Health, 3 | KI Medizin, 3 |
| [Teilkrankschreibung ab 2028: Was Ärztinnen und Ärzte bei der Teil-AU beachten müssen](https://www.aerztezeitung.de/Wirtschaft/Teil-Krankschreibung-ab-2028-Was-Aerztinnen-und-Aerzte-bei-der-Teil-AU-beachten-muessen-465357.html) | irrelevant, 5 | Digital Health, 4 |
| [STAT+: Epic’s lobbying over AI laws in its home state](https://www.statnews.com/2026/12/17/epics-lobbying-over-ai-laws-health-tech/) | KI Medizin, 3 | irrelevant, 1 |
| [PHP fixes two critical RCE flaws in Apache mod_php](https://www.bleepingcomputer.com/news/security/php-fixes-two-critical-rce-flaws-in-apache-mod-php/) | Security, 1 | Security, 3 |
| [Linux-Lücke „Dirty Wrap“ ermöglicht Rechteausweitung](https://www.heise.de/news/Dirty-Wrap-Linux-Luecke-verschafft-Root-Rechte-11565544.html) | Security, 1 | Security, 3 |
| [Oracle24Shell: 24 Jahre alte Sicherheitslücke gefährdet Oracle-Datenbankserver](https://www.golem.de/news/oracle24shell-24-jahre-alte-sicherheitsluecke-gefaehrdet-oracle-datenbankserver-2612-216483.html) | Security, 1 | Security, 3 |
| [Russian hacker jailed for attacks on U.S. and European energy facilities](https://therecord.media/russian-hacker-artem-revenskii-sentenced) | Security, 1 | Security, 3 |
| [SonicWall warns of critical SMA1000 flaw targeted in attacks](https://www.bleepingcomputer.com/news/security/sonicwall-warns-of-critical-sma1000-flaw-targeted-in-attacks/) | Security, 1 | Security, 3 |
| [When is Tamiflu actually effective? New research puts antiviral to test](https://www.statnews.com/2026/12/17/health-news-when-is-tamiflu-actually-effective-its-not-in-the-hospital/) | Digital Health, 3 | irrelevant, 1 |

## Einschränkungen

- Kleine Stichprobe (40 Artikel) und nur eine menschliche Bewerterin.
- Die KI-Antworten können bei einer Wiederholung leicht anders ausfallen.
- Bewertet wird nur Titel + Kurztext aus dem RSS-Feed, nicht der ganze Artikel.
