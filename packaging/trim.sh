# trim.sh - copies the Python packages of a build, leaving out what the program never loads.
# Sourced (bash) by build-appimage.sh and build-deb.sh.
#
#   copy_packages FROM TO        FROM: the folder pip has installed into; TO: a new folder
#
# Left out: test suites, type stubs - and of Qt (246 MB in the wheel) everything but the parts below. The
# lists name what is KEPT, so a new version of Qt cannot smuggle anything in; what a kept part needs but does
# not find is reported by check_qt.
# shellcheck shell=bash

QT_MODULES=(QtCore QtGui QtWidgets QtSvg QtOpenGL QtOpenGLWidgets QtTest)        # (the last three: pyqtgraph)
QT_LIBRARIES=(Core Gui Widgets Svg OpenGL OpenGLWidgets Test DBus XcbQpa WaylandClient WlShellIntegration)
QT_PLUGINS=(
  platforms/libqxcb.so platforms/libqwayland.so platforms/libqoffscreen.so platforms/libqminimal.so
  xcbglintegrations wayland-shell-integration wayland-decoration-client wayland-graphics-integration-client
  platformthemes platforminputcontexts/libcomposeplatforminputcontextplugin.so
  platforminputcontexts/libibusplatforminputcontextplugin.so
  imageformats/libqico.so imageformats/libqjpeg.so imageformats/libqsvg.so imageformats/libqgif.so imageformats/libqwebp.so
  iconengines
)

copy_packages() {
  local from="$1" to="$2" name plugin
  [ -d "$from/PySide6" ] || { echo "trim.sh: no PySide6 in $from" >&2; return 1; }
  mkdir -p "$to"
  tar -C "$from" --exclude='./PySide6' --exclude='./bin' --exclude='__pycache__' --exclude='tests' --exclude='*.pyi' -cf - . \
    | tar -C "$to" -xf -
  local qt="$from/PySide6" out="$to/PySide6"
  mkdir -p "$out/Qt/lib" "$out/Qt/plugins"
  cp -a "$qt/__init__.py" "$qt/_config.py" "$qt/_git_pyside_version.py" "$qt/support" "$out/"
  cp -a "$qt"/libpyside6.abi3.so.* "$out/"
  for name in "${QT_MODULES[@]}"; do cp -a "$qt/$name.abi3.so" "$out/"; done
  for name in "${QT_LIBRARIES[@]}"; do cp -a "$qt/Qt/lib/libQt6$name.so.6" "$out/Qt/lib/"; done
  cp -a "$qt"/Qt/lib/libicu*.so.* "$out/Qt/lib/"
  for plugin in "${QT_PLUGINS[@]}"; do
    mkdir -p "$out/Qt/plugins/$(dirname "$plugin")"
    cp -a "$qt/Qt/plugins/$plugin" "$out/Qt/plugins/$(dirname "$plugin")/"
  done
}

# check_qt SITE - every library of Qt that a kept part names is there too
check_qt() {
  local site="$1" file name missing=0
  while IFS= read -r -d '' file; do
    while IFS= read -r name; do
      [ -e "$site/PySide6/Qt/lib/$name" ] || { echo "trim.sh: ${file#"$site"/} needs $name, which is left out" >&2; missing=1; }
    done < <(objdump -p "$file" 2>/dev/null | awk '/NEEDED/ && $2 ~ /^lib(Qt6|icu)/ {print $2}')
  done < <(find "$site/PySide6" -name '*.so*' -type f -print0)
  return "$missing"
}
