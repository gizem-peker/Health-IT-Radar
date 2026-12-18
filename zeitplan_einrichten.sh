#!/bin/bash
# ---------------------------------------------------------------
# Richtet den automatischen Lauf von agent.py ein (macOS launchd)
# Start:  bash zeitplan_einrichten.sh
# Uhrzeit ändern: STUNDE/MINUTE anpassen und das Skript erneut ausführen
# ---------------------------------------------------------------
STUNDE=18
MINUTE=0

NAME="de.gizem.healthitradar"
ORDNER="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$ORDNER/venv/bin/python"
PLIST="$HOME/Library/LaunchAgents/$NAME.plist"

# macOS erlaubt automatisch gestarteten Programmen keinen Zugriff auf
# Dokumente, Schreibtisch und Downloads – daher dort nicht einrichten
case "$ORDNER" in
  "$HOME/Documents"*|"$HOME/Desktop"*|"$HOME/Downloads"*)
    echo "❌ Der Projektordner liegt in Dokumente/Schreibtisch/Downloads:"
    echo "   $ORDNER"
    echo "   Bitte zuerst nach ~/Projekte verschieben (siehe Anleitung)."
    exit 1 ;;
esac

if [ ! -x "$PYTHON" ]; then
  echo "❌ Python im venv nicht gefunden: $PYTHON"
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>$NAME</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PYTHON</string>
    <string>$ORDNER/agent.py</string>
  </array>
  <key>WorkingDirectory</key>
  <string>$ORDNER</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>$STUNDE</integer>
    <key>Minute</key>
    <integer>$MINUTE</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>$ORDNER/log.txt</string>
  <key>StandardErrorPath</key>
  <string>$ORDNER/log.txt</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHONUNBUFFERED</key>
    <string>1</string>
    <key>PYTHONIOENCODING</key>
    <string>utf-8</string>
  </dict>
</dict>
</plist>
EOF

# Alten Eintrag entfernen (falls vorhanden) und neu laden
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$PLIST" || { echo "❌ launchctl-Fehler"; exit 1; }

printf "✅ Eingerichtet: täglich um %02d:%02d Uhr\n" "$STUNDE" "$MINUTE"
echo "   Protokoll: $ORDNER/log.txt"
echo "   Sofort testen:  launchctl kickstart gui/$(id -u)/$NAME"
