"""
Evaluation – Schritt 1: Testdaten vorbereiten
=============================================
Holt aktuelle Artikel aus allen Feeds und wählt ANZAHL davon aus
(möglichst gleichmäßig über die Quellen verteilt).
Ergebnis: evaluation/testdaten_runde<N>.csv – darin trägst du DEINE Bewertung ein.
Artikel aus früheren Runden werden nicht noch einmal ausgewählt.

Start (im Projektordner):  python evaluation/eval_vorbereiten.py 2     (2 = Nummer der Runde)
"""

import csv
import glob
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent  # noqa: E402  (wechselt automatisch in den Projektordner)

ANZAHL = 40
ZUFALLSSTART = 42                      # gleiche Zahl = gleiche Auswahl (reproduzierbar)
RUNDE = next((a for a in sys.argv[1:] if a.isdigit()), "1")
DATEI = Path(f"evaluation/testdaten_runde{RUNDE}.csv")


def links_frueherer_runden() -> set:
    links = set()
    for datei in glob.glob("evaluation/testdaten_runde*.csv"):
        if Path(datei) == DATEI:
            continue
        with open(datei, encoding="utf-8-sig", newline="") as f:
            probe = f.read(4096)
            f.seek(0)
            trenner = ";" if probe.count(";") >= probe.count(",") else ","
            links |= {agent.link_bereinigen(z["link"]) for z in csv.DictReader(f, delimiter=trenner)
                      if z.get("link")}
    return links


def main():
    if DATEI.exists() and "--neu" not in sys.argv:
        print(f"⚠️  {DATEI} gibt es schon – deine Bewertungen werden NICHT überschrieben.")
        print(f"   Wirklich neu erstellen?  python evaluation/eval_vorbereiten.py {RUNDE} --neu")
        return

    print("📡 Lese Feeds (alle Artikel der letzten Tage, unabhängig von gesehen.json) ...")
    frueher = links_frueherer_runden()
    artikel = [a for a in agent.sammle_artikel(gesehen=set()) if a["link"] not in frueher]
    if frueher:
        print(f"   ({len(frueher)} Artikel aus früheren Runden ausgeschlossen)")

    # Gleichmäßig über die Quellen verteilen: reihum je einen Artikel pro Quelle
    zufall = random.Random(ZUFALLSSTART)
    pro_quelle = defaultdict(list)
    for a in artikel:
        pro_quelle[a["quelle"]].append(a)
    for liste in pro_quelle.values():
        zufall.shuffle(liste)
    auswahl = []
    while len(auswahl) < ANZAHL and any(pro_quelle.values()):
        for quelle in list(pro_quelle):
            if pro_quelle[quelle] and len(auswahl) < ANZAHL:
                auswahl.append(pro_quelle[quelle].pop())
    zufall.shuffle(auswahl)            # Reihenfolge mischen, damit Quellen nicht gebündelt sind

    DATEI.parent.mkdir(exist_ok=True)
    with open(DATEI, "w", encoding="utf-8-sig", newline="") as f:
        schreiber = csv.writer(f, delimiter=";")
        schreiber.writerow(["nr", "quelle", "titel", "text", "link",
                            "meine_kategorie", "meine_wichtigkeit"])
        for nr, a in enumerate(auswahl, 1):
            schreiber.writerow([nr, a["quelle"], a["titel"], a["text"], a["link"], "", ""])

    print(f"✅ {len(auswahl)} Artikel gespeichert in {DATEI}")
    print("   Jetzt die Spalten 'meine_kategorie' und 'meine_wichtigkeit' ausfüllen:")
    print("   Kategorie: d = Digital Health, k = KI in der Medizin, p = Gesundheitspolitik & Regulierung,")
    print("              s = Security, i = irrelevant")
    print("   Wichtigkeit: 1–5 (wie im System-Prompt definiert)")


if __name__ == "__main__":
    main()
