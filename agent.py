"""
Health-IT Radar – KI-Agent für einen wöchentlichen News-Bericht
================================================================
Ablauf:
  1. RSS-Feeds lesen (nur neue Artikel der letzten TAGE Tage)
  2. Gemini entscheidet für jeden Artikel: Welche Sektion? Wie wichtig? Kurze Zusammenfassung
  3. Python baut daraus den Bericht (Links kommen aus dem Feed, NICHT von der KI)
  4. Bericht als Markdown-Datei speichern

Start:  python agent.py
"""

import glob
import json
import os
import re
import smtplib
import sys
import time
from email.message import EmailMessage
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import markdown
import requests
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

# Immer im Projektordner arbeiten – auch wenn das Programm automatisch (launchd) gestartet wird
PROJEKTORDNER = Path(__file__).resolve().parent
os.chdir(PROJEKTORDNER)
load_dotenv(PROJEKTORDNER / ".env")

# ---------------------------------------------------------------
# EINSTELLUNGEN – hier kannst du alles anpassen
# ---------------------------------------------------------------
# Modelle der Reihe nach: Ist eines überlastet, wird beim nächsten Versuch das nächste genutzt
MODELLE = ["gemini-3.5-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite"]
TAGE = 7                         # nur Artikel der letzten 7 Tage
MAX_PRO_FEED = 50                # max. Artikel pro Quelle
MAX_PRO_SEKTION = 6              # so viele Meldungen pro Sektion im Bericht
MIN_WICHTIGKEIT = 3              # Meldungen unter diesem Wert (1–5) werden weggelassen
PAKETGROESSE = 25                # so viele Artikel pro Gemini-Anfrage
ZEITLIMIT_SEK = 180              # max. Wartezeit pro Gemini-Anfrage
VERSUCHE = 3                     # bei Fehlern (z. B. Gemini überlastet) so oft neu versuchen

# Alle Quellen landen in einem Topf – Gemini sortiert sie in die Sektionen ein.
FEEDS = {
    # Gesundheit / Digital Health (DE + international)
    "Deutsches Ärzteblatt":    "https://www.aerzteblatt.de/rss/news.asp",
    "Ärzte Zeitung":           "https://www.aerztezeitung.de/News.rss",
    "STAT News":               "https://www.statnews.com/feed/",
    "heise Digital Health":    "https://www.heise.de/thema/Digital-Health.xml",
    "heise KI":                "https://www.heise.de/thema/Kuenstliche-Intelligenz.xml",  # KI allgemein, Gemini filtert Medizin heraus
    # Falls die Themen-Feeds nicht funktionieren, stattdessen alle heise-News nehmen:
    # "heise online":          "https://www.heise.de/rss/heise-atom.xml",
    # KI in der Medizin (Fachjournal)
    "npj Digital Medicine":    "https://www.nature.com/npjdigitalmed.rss",
    # Security (DE + international + Gesundheitssektor)
    "heise Security":          "https://www.heise.de/security/rss/news-atom.xml",
    "Golem Security":          "https://rss.golem.de/rss.php?tp=sec&feed=RSS2.0",
    "BleepingComputer":        "https://www.bleepingcomputer.com/feed/",
    "The Record":              "https://therecord.media/feed",
    "HIPAA Journal":           "https://www.hipaajournal.com/feed/",
    # Optional – auf deinem Mac testen und dann aktivieren (# entfernen):
    # "BSI Allianz für Cyber-Sicherheit": "https://www.bsi.bund.de/SiteGlobals/Functions/RSSFeed/RSSNewsfeed/ACS_RSSNewsfeed.xml",
}

SEKTIONEN = {
    "digital_health": "🏥 Digital Health",
    "ki_medizin":     "🤖 KI in der Medizin",
    "politik":        "🏛️ Gesundheitspolitik & Regulierung",
    "security":       "🛡️ Cyberangriffe & IT-Security",
}

# Bei gleicher Wichtigkeit werden diese Quellen bevorzugt (Gesundheitsbezug)
GESUNDHEITSQUELLEN = {"HIPAA Journal", "Deutsches Ärzteblatt", "Ärzte Zeitung",
                      "heise Digital Health", "npj Digital Medicine", "STAT News"}
MAX_PRO_QUELLE = 2               # höchstens so viele Meldungen pro Quelle und Sektion

# Kennzeichen für Bezahlartikel im Titel (werden durch 🔒 ersetzt)
BEZAHL_MUSTER = re.compile(r"^\s*(STAT\+:|heise\+\s*\||\(g\+\))\s*")

# Tages-Sammelmeldungen (z. B. heise "Mittwoch: ...") werden ohne KI aussortiert
SAMMELMELDUNG_MUSTER = re.compile(r"^(Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag)\s*:")

# Grußzeile am Ende der E-Mail (frei änderbar, leer lassen = keine Grußzeile)
MAIL_GRUSS = "Viel Spaß beim Lesen!\nDein Health-IT Radar"

GESEHEN_DATEI = "gesehen.json"
GENUTZTE_MODELLE: list[str] = []   # wird während eines Laufs gefüllt (für die Evaluation)   # Gedächtnis des Agenten: welche Links schon verarbeitet wurden

# ---------------------------------------------------------------
# Anweisung an die KI (die "Rolle" des Agenten)
# ---------------------------------------------------------------
SYSTEM_ANWEISUNG = """
# ROLLE
Du bist ein erfahrener Health-IT-Analyst. Du erstellst einen News-Überblick
für ein Team in einem deutschen Krankenhauskonzern.

# KONTEXT: WER LIEST DEN BERICHT?
Das Team berät Kliniken bei der Einführung datenbasierter Systeme, vor allem KI und
klinische Entscheidungsunterstützung (CDSS). Arbeitsschwerpunkte: Anforderungsmanagement,
Prozesse, Regulierung (MDR, EU AI Act, KHZG, NIS2/KRITIS, DSGVO) und Interoperabilität (FHIR).
Die Leser haben wenig Zeit: Sie wollen in 5 Minuten wissen, was wirklich wichtig war.

# AUFGABE
Du erhältst eine nummerierte Liste von Artikeln im Format [Nr] Titel / Quelle / Text.
Gib für JEDEN Artikel genau einen Eintrag zurück: nr, kategorie, wichtigkeit, zusammenfassung.

# KATEGORIEN (genau eine pro Artikel)
- "digital_health": Digitalisierung im Gesundheitswesen – Krankenhaus-IT, ePA, E-Rezept,
  Telematikinfrastruktur, Telemedizin, DiGA, Interoperabilität (FHIR), Software in der Medizintechnik.
- "ki_medizin": Künstliche Intelligenz / Machine Learning in Medizin und Gesundheitswesen –
  Diagnostik, CDSS, klinische Studien zu KI, KI-Regulierung mit Gesundheitsbezug.
- "politik": Gesetze, Verordnungen, Vergütungs- und Abrechnungsregeln, Beschlüsse von
  Behörden oder Selbstverwaltung (z. B. G-BA) mit direkter Auswirkung auf Abläufe, Dokumentation
  oder Abrechnung in Kliniken – z. B. Krankenhausreform, AU-Regeln, GOÄ/EBM, Versorgungsverträge.
- "security": Cyberangriffe, Datenlecks, Ransomware, kritische Sicherheitslücken,
  Security-Regulierung (z. B. NIS2) – weltweit und branchenübergreifend.
- "irrelevant": alles andere, z. B. reine Medizin ohne IT-Bezug, allgemeine Gesundheitspolitik
  ohne konkrete Auswirkung auf Kliniken, Urteile zu Einzelfällen, Pharma-Wirtschaft,
  Personalien, Unternehmensfinanzen, Verbraucher-Gadgets.
Passt ein Artikel zu zwei Kategorien (z. B. Cyberangriff auf ein KI-System), wähle die,
die den Kern der Meldung trifft. Regulierung zu Digitalisierung, KI oder Security gehört in
die jeweilige Fachkategorie; "politik" nur für die übrigen Regeln.

# WICHTIGKEIT (1–5)
5 = Direkt relevant für deutsche Kliniken: Angriff auf eine Klinik in Deutschland/Europa,
    neue gesetzliche Pflicht oder Frist, kritische Lücke in verbreiteter Klinik- oder Medizintechnik-Software.
4 = Wichtige Entwicklung im Gesundheitswesen mit Europa-Bezug oder bedeutende Studie zu KI
    im klinischen Einsatz.
3 = Relevanter Trend oder Vorfall im Gesundheitswesen außerhalb Europas; großer Cyberangriff
    in einer anderen Branche.
2 = Randthema, nur indirekt relevant.
1 = Kaum relevant.

Zusätzliche Regeln:
- Cyberangriff oder Datenleck bei einer Gesundheitseinrichtung (weltweit): mindestens 4.
- Allgemeine Berichte über KI-gestützte Angriffe ohne konkreten Vorfall: höchstens 3.
- Sicherheitslücken in allgemeiner IT ohne Bezug zum Gesundheitswesen: höchstens 2 – außer bei
  Systemen, die in Kliniken verbreitet sind (z. B. Exchange, VPN-Gateways, Citrix, Firewalls)
  und bereits aktiv ausgenutzt werden: dann 3–4.
- Gerüchte, Spekulationen oder unbestätigte Meldungen: höchstens 2.
- Einzelne wissenschaftliche Studien ohne direkten Bezug zum Klinikbetrieb: höchstens 3.
- Sammelmeldungen, Newsletter, Tagesüberblicke oder Podcast-Folgen mit mehreren Themen: "irrelevant".

# DOPPELTE MELDUNGEN
Berichten mehrere Artikel über dasselbe Ereignis, bewerte nur den informativsten normal.
Gib allen anderen Artikeln zum selben Ereignis wichtigkeit 1.

# REGELN FÜR DIE ZUSAMMENFASSUNG
- Auf Deutsch, 2–3 kurze Sätze: Was ist passiert, wer ist betroffen, was sind die wichtigsten Fakten?
- Nur so lang, wie der Text Informationen hergibt. Ist der Text sehr kurz, reicht ein Satz.
- Keine eigene Bewertung oder Einordnung (z. B. "Das ist wichtig für ..."), nur den Inhalt des Artikels.
- Verwende NUR Fakten aus dem gegebenen Text. Erfinde keine Zahlen, Namen, Daten oder Ursachen.
- Sachlich und neutral, keine Werbesprache. Fachbegriffe (z. B. Ransomware, FHIR) beibehalten.
"""


class Bewertung(BaseModel):
    nr: int
    kategorie: Literal["digital_health", "ki_medizin", "politik", "security", "irrelevant"]
    wichtigkeit: int = Field(ge=1, le=5)
    zusammenfassung: str


# ---------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------
def html_entfernen(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def link_bereinigen(link: str) -> str:
    """Entfernt Tracking-Parameter (utm_..., wt_...), damit derselbe Artikel als gleich erkannt wird."""
    teile = urlsplit(link)
    rest = [(k, v) for k, v in parse_qsl(teile.query)
            if not k.lower().startswith(("utm_", "wt_"))]
    return urlunsplit((teile.scheme, teile.netloc, teile.path, urlencode(rest), ""))


def lade_gesehen() -> set:
    if os.path.exists(GESEHEN_DATEI):
        with open(GESEHEN_DATEI, encoding="utf-8") as f:
            return {link_bereinigen(l) for l in json.load(f)}
    return set()


def speichere_gesehen(links: set) -> None:
    with open(GESEHEN_DATEI, "w", encoding="utf-8") as f:
        json.dump(sorted(links), f, indent=1)


# ---------------------------------------------------------------
# Schritt 1: Feeds lesen
# ---------------------------------------------------------------
def sammle_artikel(gesehen: set) -> list[dict]:
    grenze = datetime.now() - timedelta(days=TAGE)
    artikel = []
    schon_gesammelt, titel_gesammelt = set(), set()
    for quelle, url in FEEDS.items():
        # Feed mit "requests" laden (bringt eigene SSL-Zertifikate mit),
        # danach mit feedparser auswerten
        try:
            antwort = requests.get(url, timeout=20,
                                   headers={"User-Agent": "Mozilla/5.0 HealthITRadar"})
            antwort.raise_for_status()
        except Exception as fehler:
            print(f"  ⚠️  {quelle}: Feed konnte nicht geladen werden – übersprungen ({fehler})")
            continue
        feed = feedparser.parse(antwort.content)
        if not feed.entries:
            print(f"  ⚠️  {quelle}: Feed enthält keine Artikel – übersprungen")
            continue
        neu = 0
        for e in feed.entries[:MAX_PRO_FEED]:
            if not e.get("link"):
                continue
            link = link_bereinigen(e.get("link"))
            titel = html_entfernen(e.get("title", ""))
            if link in gesehen or link in schon_gesammelt or titel.lower() in titel_gesammelt:
                continue                      # schon verarbeitet oder doppelt (z. B. in zwei heise-Feeds)
            if SAMMELMELDUNG_MUSTER.match(titel):
                continue                      # Tagesüberblick, kein eigener Artikel
            datum = e.get("published_parsed") or e.get("updated_parsed")
            if datum and datetime.fromtimestamp(time.mktime(datum)) < grenze:
                continue
            schon_gesammelt.add(link)
            titel_gesammelt.add(titel.lower())
            artikel.append({
                "quelle": quelle,
                "titel": titel,
                "text": html_entfernen(e.get("summary", ""))[:600],
                "link": link,
            })
            neu += 1
        print(f"  ✓ {quelle}: {neu} neue Artikel")
    return artikel


# ---------------------------------------------------------------
# Schritt 2: Gemini bewerten lassen (in Paketen à PAKETGROESSE Artikel)
# ---------------------------------------------------------------
def artikel_als_text(artikel: list[dict]) -> str:
    return "\n\n".join(
        f"[{i}] {a['titel']}\nQuelle: {a['quelle']}\nText: {a['text']}"
        for i, a in enumerate(artikel)
    )


def bewerte_mit_ki(artikel: list[dict]) -> tuple[list[Bewertung], set]:
    """Bewertet die Artikel in Paketen. Gibt Bewertungen + die erfolgreich bewerteten Links zurück."""
    client = genai.Client(
        api_key=os.getenv("GEMINI_API_KEY"),
        http_options={"timeout": ZEITLIMIT_SEK * 1000},   # Angabe in Millisekunden
    )
    alle_bewertungen, erledigt = [], set()
    GENUTZTE_MODELLE.clear()
    pakete = range(0, len(artikel), PAKETGROESSE)
    for teil, start in enumerate(pakete, 1):
        paket = artikel[start:start + PAKETGROESSE]
        print(f"   Paket {teil}/{len(pakete)} ({len(paket)} Artikel) ...", flush=True)
        ergebnis = None
        for versuch in range(1, VERSUCHE + 1):
            modell = MODELLE[(versuch - 1) % len(MODELLE)]
            if versuch > 1:
                print(f"   🔁 Paket {teil}: Versuch {versuch} mit {modell}")
            try:
                antwort = client.models.generate_content(
                    model=modell,
                    contents=artikel_als_text(paket),
                    config={
                        "system_instruction": SYSTEM_ANWEISUNG,
                        "response_mime_type": "application/json",
                        "response_schema": list[Bewertung],
                    },
                )
                if antwort.parsed is None:     # Antwort passt nicht zum Schema -> wie ein Fehler behandeln
                    raise ValueError("Antwort nicht im erwarteten Format")
                ergebnis = antwort.parsed
                GENUTZTE_MODELLE.append(modell)   # merken, welches Modell geantwortet hat
                break
            except Exception as fehler:
                if versuch < VERSUCHE:
                    warte = 10 * versuch
                    print(f"   ⏳ Paket {teil}: Fehler ({str(fehler)[:60]}...) – nächster Versuch in {warte} s")
                    time.sleep(warte)
                else:
                    print(f"   ⚠️  Paket {teil} fehlgeschlagen – wird beim nächsten Lauf wiederholt ({str(fehler)[:120]})")
        if ergebnis is None:
            continue
        for b in ergebnis:
            if 0 <= b.nr < len(paket):
                b.nr += start            # Nummer im Paket -> Nummer in der Gesamtliste
                alle_bewertungen.append(b)
        erledigt |= {a["link"] for a in paket}
    return alle_bewertungen, erledigt


# ---------------------------------------------------------------
# Schritt 3: Bericht bauen (Python, nicht KI → Links sind garantiert echt)
# ---------------------------------------------------------------
def baue_bericht(artikel: list[dict], bewertungen: list[Bewertung]) -> str:
    heute = date.today()
    zeilen = [
        f"# Health-IT Radar – {heute.strftime('%d.%m.%Y')}",
        f"*{len(artikel)} neue Artikel seit dem letzten Lauf geprüft "
        f"(höchstens {TAGE} Tage alt) · automatisch erstellt mit KI – "
        f"Zusammenfassungen bitte anhand der Originalquelle prüfen. 🔒 = Bezahlartikel.*",
        "",
    ]
    for schluessel, ueberschrift in SEKTIONEN.items():
        treffer = [
            b for b in bewertungen
            if b.kategorie == schluessel
            and b.wichtigkeit >= MIN_WICHTIGKEIT
            and 0 <= b.nr < len(artikel)
        ]
        # Sortierung: zuerst Wichtigkeit, bei Gleichstand Gesundheitsquellen zuerst
        treffer.sort(key=lambda b: (-b.wichtigkeit,
                                    artikel[b.nr]["quelle"] not in GESUNDHEITSQUELLEN))
        # Auswahl mit Obergrenze pro Quelle, damit keine Quelle eine Sektion füllt
        auswahl, pro_quelle = [], {}
        for b in treffer:
            quelle = artikel[b.nr]["quelle"]
            if pro_quelle.get(quelle, 0) >= MAX_PRO_QUELLE:
                continue
            pro_quelle[quelle] = pro_quelle.get(quelle, 0) + 1
            auswahl.append(b)
            if len(auswahl) == MAX_PRO_SEKTION:
                break
        zeilen.append(f"## {ueberschrift}")
        if not auswahl:
            zeilen += ["_Keine relevanten Meldungen in diesem Zeitraum._", ""]
            continue
        for b in auswahl:
            a = artikel[b.nr]
            titel = a["titel"]
            if BEZAHL_MUSTER.match(titel):
                titel = "🔒 " + BEZAHL_MUSTER.sub("", titel)
            zeilen += [
                f"**{titel}** ({'★' * b.wichtigkeit})  ",
                f"{b.zusammenfassung}  ",
                f"[{a['quelle']}]({a['link']})",
                "",
            ]
    return "\n".join(zeilen)


# ---------------------------------------------------------------
# Schritt 4: Bericht per E-Mail senden (Gmail mit App-Passwort)
# ---------------------------------------------------------------
def sende_mail(bericht: str, betreff: str) -> None:
    absender = os.getenv("MAIL_ABSENDER")
    passwort = os.getenv("MAIL_APP_PASSWORT")
    empfaenger = os.getenv("MAIL_EMPFAENGER")
    if not (absender and passwort and empfaenger):
        print("ℹ️  Keine Mail-Einstellungen in .env – Bericht wird nicht gemailt.")
        return

    if MAIL_GRUSS:
        gruss_md = "  \n".join(MAIL_GRUSS.splitlines())   # Zeilenumbrüche für Markdown
        bericht = f"{bericht}\n\n---\n\n{gruss_md}\n"
    html = markdown.markdown(bericht)
    nachricht = EmailMessage()
    nachricht["Subject"] = betreff
    nachricht["From"] = absender
    nachricht["To"] = empfaenger
    nachricht.set_content(bericht)                       # Textversion
    nachricht.add_alternative(
        f"<html><body style='font-family:Arial,sans-serif;max-width:720px'>{html}</body></html>",
        subtype="html",
    )
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
            server.login(absender, passwort.replace(" ", ""))
            server.send_message(nachricht)
        print(f"📧 Bericht per Mail gesendet an {empfaenger}")
    except Exception as fehler:
        # Der Bericht ist trotzdem als Datei gespeichert
        print(f"⚠️  Mail konnte nicht gesendet werden: {fehler}")


def teste_mail() -> None:
    """Schickt den neuesten vorhandenen Bericht – ohne Feeds und ohne Gemini."""
    berichte = sorted(glob.glob("bericht_*.md"), key=os.path.getmtime)
    if not berichte:
        print("Kein Bericht gefunden – zuerst einmal 'python agent.py' ausführen.")
        return
    with open(berichte[-1], encoding="utf-8") as f:
        sende_mail(f.read(), f"[Test] Health-IT Radar – {berichte[-1]}")


# ---------------------------------------------------------------
# Hauptprogramm
# ---------------------------------------------------------------
def main():
    print(f"\n===== Lauf am {datetime.now().strftime('%d.%m.%Y %H:%M')} =====")
    print("📡 Lese Feeds ...")
    gesehen = lade_gesehen()
    artikel = sammle_artikel(gesehen)
    if not artikel:
        print("Keine neuen Artikel – kein Bericht nötig.")
        return

    print(f"🤖 Gemini bewertet {len(artikel)} Artikel ...")
    bewertungen, erledigt = bewerte_mit_ki(artikel)
    if not erledigt:
        print("❌ Keine Bewertung erfolgreich – kein Bericht erstellt.")
        return

    bericht = baue_bericht(artikel, bewertungen)
    dateiname = f"bericht_{date.today().isoformat()}.md"
    if os.path.exists(dateiname):     # zweiter Lauf am selben Tag: alten Bericht nicht überschreiben
        dateiname = f"bericht_{datetime.now().strftime('%Y-%m-%d_%H%M')}.md"
    with open(dateiname, "w", encoding="utf-8") as f:
        f.write(bericht)

    # Erst NACH Erfolg als "gesehen" markieren
    speichere_gesehen(gesehen | erledigt)
    print(f"✅ Fertig: {dateiname}")

    sende_mail(bericht, f"Health-IT Radar – {date.today().strftime('%d.%m.%Y')}")


if __name__ == "__main__":
    if "--test-mail" in sys.argv:
        teste_mail()
    else:
        main()
