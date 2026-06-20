#!/bin/bash
# Builds "YouTube Transcript.app" on your Desktop from this repo.
# Run from Terminal:   bash install/macos/build_mac_app.command
set -e

APP_NAME="YouTube Transcript"
APP="$HOME/Desktop/$APP_NAME.app"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="$REPO/src"

echo "Building $APP_NAME ..."
[ -f "$SRC/get_transcript.py" ] || { echo "X  src/ not found. Run this from inside the cloned repo."; exit 1; }

PYBIN="$(command -v python3 || true)"
[ -n "$PYBIN" ] || { echo "X  python3 not found. Install from python.org and re-run."; exit 1; }
echo "   python: $PYBIN"
"$PYBIN" -c "import tkinter" 2>/dev/null || { echo "X  This python3 has no Tkinter (use the python.org build)."; exit 1; }
"$PYBIN" -c "import youtube_transcript_api" 2>/dev/null || { echo "X  Run:  \"$PYBIN\" -m pip install youtube-transcript-api yt-dlp"; exit 1; }

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$SRC/get_transcript.py" "$SRC/transcript_app.py" "$APP/Contents/Resources/"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>YouTube Transcript</string>
  <key>CFBundleDisplayName</key><string>YouTube Transcript</string>
  <key>CFBundleIdentifier</key><string>local.tools.youtube-transcript</string>
  <key>CFBundleVersion</key><string>1.3</string>
  <key>CFBundleShortVersionString</key><string>1.3</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>LSMinimumSystemVersion</key><string>10.13</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/launcher" <<'LAUNCH'
#!/bin/bash
HERE="$(cd "$(dirname "$0")/../Resources" && pwd)"
mkdir -p "$HOME/Library/Logs" 2>/dev/null
export PATH="$(dirname __PYBIN__):/usr/local/bin:/opt/homebrew/bin:$PATH"
exec __PYBIN__ "$HERE/transcript_app.py" >>"$HOME/Library/Logs/YouTubeTranscript.log" 2>&1
LAUNCH
sed -i '' "s#__PYBIN__#\"$PYBIN\"#g" "$APP/Contents/MacOS/launcher"
chmod +x "$APP/Contents/MacOS/launcher"
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true

echo ""
echo "DONE.  Created:  $APP"
echo "Double-click \"$APP_NAME\" on your Desktop to open the dashboard."
