#!/usr/bin/env bash
# Builds dist/LocalMind-<version>-<arch>.AppImage: one file that beginners download and double-click.
# Runs in GitHub Actions on every release tag (see .github/workflows/release.yml).
set -euo pipefail
cd "$(dirname "$0")/.."
ARCH="$(uname -m)"
VERSION="$(python3 -c 'import localmind; print(localmind.__version__)')"

./packaging/build-binary.sh

rm -rf AppDir
mkdir -p AppDir/usr/bin AppDir/usr/share/applications AppDir/usr/share/icons/hicolor/scalable/apps
cp -r dist/LocalMind/. AppDir/usr/bin/
cp localmind/assets/localmind.svg AppDir/localmind.svg
cp localmind/assets/localmind.png AppDir/.DirIcon
mkdir -p AppDir/usr/share/icons/hicolor/256x256/apps
cp localmind/assets/localmind.png AppDir/usr/share/icons/hicolor/256x256/apps/localmind.png
cp localmind/assets/localmind.svg AppDir/usr/share/icons/hicolor/scalable/apps/localmind.svg
cp packaging/localmind.desktop AppDir/localmind.desktop
cp packaging/localmind.desktop AppDir/usr/share/applications/
cp packaging/AppRun AppDir/AppRun
chmod +x AppDir/AppRun

TOOL="build/appimagetool-${ARCH}.AppImage"
if [ ! -x "$TOOL" ]; then
    curl -fsSL -o "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$TOOL"
fi
# --appimage-extract-and-run lets this work on machines without FUSE (like CI).
ARCH="$ARCH" VERSION="$VERSION" "$TOOL" --appimage-extract-and-run AppDir "dist/LocalMind-${VERSION}-${ARCH}.AppImage"
echo "Built dist/LocalMind-${VERSION}-${ARCH}.AppImage"
