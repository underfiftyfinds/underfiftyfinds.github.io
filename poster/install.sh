#!/bin/bash
# Under Fifty Finds poster installer. Run in Terminal:
#   curl -fsSL https://underfiftyfinds.github.io/poster/install.sh -o /tmp/ufp_install.sh && bash /tmp/ufp_install.sh
set -e
DIR="$HOME/.underfiftyfinds"
PLIST="$HOME/Library/LaunchAgents/com.underfiftyfinds.poster.plist"
mkdir -p "$DIR" "$HOME/Library/LaunchAgents"
echo "Checking Python..."
if ! /usr/bin/python3 -c "import sys; assert sys.version_info >= (3, 8)" 2>/dev/null; then
  echo "Python 3 is missing. macOS will offer to install 'Command Line Tools'. Click Install, wait for it to finish, then run this installer again."
  xcode-select --install || true
  exit 1
fi
echo "Downloading the poster..."
curl -fsSL "https://underfiftyfinds.github.io/poster/ufp_poster.py?t=$(date +%s)" -o "$DIR/ufp_poster.py"
chmod 700 "$DIR"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.underfiftyfinds.poster</string>
  <key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/ufp_poster.py</string><string>run</string></array>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$DIR/launchd.out</string>
  <key>StandardErrorPath</key><string>$DIR/launchd.err</string>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null || true
echo "Now the one-time Pinterest setup:"
/usr/bin/python3 "$DIR/ufp_poster.py" setup
launchctl load "$PLIST"
echo ""
echo "Done. The poster runs every 30 minutes while your Mac is awake."
