"""
Evaluation – Schritt 2: KI-Bewertung mit meiner Bewertung vergleichen
=====================================================================
Liest evaluation/testdaten_runde<N>.csv (mit deinen Bewertungen), lässt Gemini dieselben
Artikel mit demselben System-Prompt bewerten und vergleicht beides.
Ergebnis: evaluation/ergebnis_runde<N>.md (+ evaluation/modell_antworten_runde<N>.csv)

Start (im Projektordner):  python evaluation/eval_auswerten.py 2     (2 = Nummer der Runde)
Ohne neue KI-Anfrage, mit den gespeicherten Antworten:  ... eval_auswerten.py 2 --gespeichert
"""

import csv
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent  # noqa: E402  (wechselt automatisch in den Projektordner)

RUNDE = next((a for a in sys.argv[1:] if a.isdigit()), "1")
EINGABE = Path(f"evaluation/testdaten_runde{RUNDE}.csv")
AUSGABE = Path(f"evaluation/ergebnis_runde{RUNDE}.md")
ANTWORTEN = Path(f"evaluation/modell_antworten_runde{RUNDE}.csv")

KATEGORIEN = ["digital_health", "ki_medizin", "politik", "security", "irrelevant"]
KURZ = {"d": "digital_health", "digital": "digital_health", "digital_health": "digital_health",
        "k": "ki_medizin", "ki": "ki_medizin", "ki_medizin": "ki_medizin",
        "p": "politik", "politik": "politik",
        "s": "security", "security": "security",
        "i": "irrelevant", "irrelevant": "irrelevant"}
NAMEN = {"digital_health": "Digital Health", "ki_medizin": "KI Medizin", "politik": "Politik",
         "security": "Security", "irrelevant": "irrelevant"}


def lade_testdaten() -> list[dict]:
    if not EINGABE.exists():
        sys.exit(f"❌ {EINGABE} fehlt – zuerst: python evaluation/eval_vorbereiten.py {RUNDE}")
    with open(EINGABE, encoding="utf-8-sig", newline="") as f:
        probe = f.read(4096)
        f.seek(0)
        trenner = ";" if probe.count(";") >= probe.count(",") else ","
        zeilen = list(csv.DictReader(f, delimiter=trenner))

    daten, fehler = [], []
    for z in zeilen:
        kat = KURZ.get((z.get("meine_kategorie") or "").strip().lower())
        wert = (z.get("meine_wichtigkeit") or "").strip()
        if not kat or wert not in {"1", "2", "3", "4", "5"}:
            fehler.append(z.get("nr", "?"))
            continue
        daten.append({**z, "meine_kategorie": kat, "meine_wichtigkeit": int(wert)})
    if fehler:
        sys.exit(f"❌ Zeilen ohne gültige Bewertung (nr): {', '.join(fehler)}\n"
                 "   Kategorie: d / k / p / s / i   ·   Wichtigkeit: 1–5")
    return daten


def im_bericht(kategorie: str, wichtigkeit: int) -> bool:
    return kategorie != "irrelevant" and wichtigkeit >= agent.MIN_WICHTIGKEIT


def prozent(teil: int, ganz: int) -> str:
    return f"{100 * teil / ganz:.0f} %" if ganz else "–"


def main():
    daten = lade_testdaten()
    artikel = [{"quelle": d["quelle"], "titel": d["titel"], "text": d["text"], "link": d["link"]}
               for d in daten]

    gespeichert = "--gespeichert" in sys.argv
    if gespeichert:
        ki = lade_gespeicherte_antworten(daten)
        modelle = "gespeicherte Modellantworten"
    else:
        print(f"🤖 Gemini bewertet {len(artikel)} Testartikel ...")
        bewertungen, _ = agent.bewerte_mit_ki(artikel)
        ki = {b.nr: b for b in bewertungen}
        modelle = ", ".join(f"{m} ({c}×)" for m, c in Counter(agent.GENUTZTE_MODELLE).items())

    paare = [(d, ki[i]) for i, d in enumerate(daten) if i in ki]
    fehlend = len(daten) - len(paare)
    if not paare:
        sys.exit("❌ Keine KI-Bewertungen erhalten – später erneut versuchen.")

    # --- Kennzahlen -------------------------------------------------
    n = len(paare)
    kat_gleich = sum(d["meine_kategorie"] == b.kategorie for d, b in paare)

    matrix = Counter((d["meine_kategorie"], b.kategorie) for d, b in paare)

    ich_ja = [im_bericht(d["meine_kategorie"], d["meine_wichtigkeit"]) for d, _ in paare]
    ki_ja = [im_bericht(b.kategorie, b.wichtigkeit) for _, b in paare]
    beide_ja = sum(a and b for a, b in zip(ich_ja, ki_ja))
    bericht_gleich = sum(a == b for a, b in zip(ich_ja, ki_ja))
    praezision = prozent(beide_ja, sum(ki_ja))    # von dem, was die KI zeigt: wie viel hätte ich auch gezeigt?
    vollstaendig = prozent(beide_ja, sum(ich_ja))  # von dem, was ich zeigen würde: wie viel zeigt die KI?

    relevant = [(d, b) for d, b in paare
                if d["meine_kategorie"] != "irrelevant" and b.kategorie != "irrelevant"]
    diff = [b.wichtigkeit - d["meine_wichtigkeit"] for d, b in relevant]
    w_gleich = sum(x == 0 for x in diff)
    w_eins = sum(abs(x) <= 1 for x in diff)
    mittl_abw = sum(abs(x) for x in diff) / len(diff) if diff else 0
    tendenz = sum(diff) / len(diff) if diff else 0

    # --- Bericht ----------------------------------------------------
    z = [
        f"# Evaluation Runde {RUNDE}: KI-Bewertung vs. menschliche Bewertung",
        "",
        f"*Stand: {datetime.now().strftime('%d.%m.%Y')} · {n} Artikel · "
        f"Modell(e): {modelle}"
        + (f" · {fehlend} Artikel ohne KI-Antwort" if fehlend else "") + "*",
        "",
        "Vergleich der Einordnung durch Gemini (gleicher System-Prompt wie im Agenten) "
        "mit meiner eigenen Bewertung derselben Artikel.",
        "",
        "## Kennzahlen",
        "",
        "| Kennzahl | Ergebnis |",
        "| --- | --- |",
        f"| Gleiche Kategorie | {kat_gleich}/{n} ({prozent(kat_gleich, n)}) |",
        f"| Gleiche Entscheidung „kommt in den Bericht“ | {bericht_gleich}/{n} ({prozent(bericht_gleich, n)}) |",
        f"| Präzision (KI zeigt nur, was ich auch zeigen würde) | {praezision} |",
        f"| Vollständigkeit (KI zeigt alles, was ich zeigen würde) | {vollstaendig} |",
        f"| Wichtigkeit exakt gleich* | {w_gleich}/{len(diff)} ({prozent(w_gleich, len(diff))}) |",
        f"| Wichtigkeit höchstens ±1* | {w_eins}/{len(diff)} ({prozent(w_eins, len(diff))}) |",
        f"| Mittlere Abweichung Wichtigkeit* | {mittl_abw:.2f} Sterne |",
        f"| Tendenz der KI* | {tendenz:+.2f} Sterne ({'strenger' if tendenz < 0 else 'großzügiger' if tendenz > 0 else 'neutral'}) |",
        "",
        "*nur Artikel, die beide als relevant eingestuft haben",
        "",
        "## Kategorien im Vergleich",
        "",
        "Zeilen: meine Einordnung · Spalten: Einordnung der KI",
        "",
        "| ich \\ KI | " + " | ".join(NAMEN[k] for k in KATEGORIEN) + " |",
        "| --- |" + " --- |" * len(KATEGORIEN),
    ]
    for ich in KATEGORIEN:
        z.append(f"| **{NAMEN[ich]}** | " + " | ".join(str(matrix[(ich, k)]) for k in KATEGORIEN) + " |")

    # Wichtigkeit zählt nur, wenn beide den Artikel für relevant halten
    abweichungen = [(d, b) for d, b in paare
                    if d["meine_kategorie"] != b.kategorie
                    or (d["meine_kategorie"] != "irrelevant"
                        and abs(d["meine_wichtigkeit"] - b.wichtigkeit) >= 2)]
    z += ["", f"## Deutliche Abweichungen ({len(abweichungen)})", "",
          "Andere Kategorie – oder bei beidseitig relevanten Artikeln: Wichtigkeit um 2 oder mehr Sterne verschieden.", "",
          "| Artikel | ich | KI |", "| --- | --- | --- |"]
    for d, b in abweichungen:
        titel = d["titel"].replace("|", "\\|")   # senkrechte Striche würden die Tabelle zerlegen
        z.append(f"| [{titel}]({d['link']}) | {NAMEN[d['meine_kategorie']]}, {d['meine_wichtigkeit']} "
                 f"| {NAMEN[b.kategorie]}, {b.wichtigkeit} |")
    z += ["", "## Einschränkungen", "",
          f"- Kleine Stichprobe ({n} Artikel) und nur eine menschliche Bewerterin.",
          "- Die KI-Antworten können bei einer Wiederholung leicht anders ausfallen.",
          "- Bewertet wird nur Titel + Kurztext aus dem RSS-Feed, nicht der ganze Artikel.",
          ""]
    AUSGABE.write_text("\n".join(z), encoding="utf-8")

    if not gespeichert:
        speichere_antworten(paare)

    print(f"✅ Gleiche Kategorie: {prozent(kat_gleich, n)} · "
          f"gleiche Bericht-Entscheidung: {prozent(bericht_gleich, n)}")
    print(f"   Details: {AUSGABE}")


def lade_gespeicherte_antworten(daten: list[dict]) -> dict:
    if not ANTWORTEN.exists():
        sys.exit(f"❌ {ANTWORTEN} fehlt – ohne --gespeichert ausführen.")
    with open(ANTWORTEN, encoding="utf-8-sig", newline="") as f:
        gespeichert = {z["nr"]: z for z in csv.DictReader(f, delimiter=";")}
    ki = {}
    for i, d in enumerate(daten):
        z = gespeichert.get(d["nr"])
        if z:
            ki[i] = agent.Bewertung(nr=i, kategorie=z["ki_kategorie"],
                                    wichtigkeit=int(z["ki_wichtigkeit"]),
                                    zusammenfassung=z["ki_zusammenfassung"])
    return ki


def speichere_antworten(paare) -> None:
    with open(ANTWORTEN, "w", encoding="utf-8-sig", newline="") as f:
        s = csv.writer(f, delimiter=";")
        s.writerow(["nr", "titel", "meine_kategorie", "meine_wichtigkeit",
                    "ki_kategorie", "ki_wichtigkeit", "ki_zusammenfassung"])
        for d, b in paare:
            s.writerow([d["nr"], d["titel"], d["meine_kategorie"], d["meine_wichtigkeit"],
                        b.kategorie, b.wichtigkeit, b.zusammenfassung])


if __name__ == "__main__":
    main()
