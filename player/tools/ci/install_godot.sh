#!/usr/bin/env bash
# Installs Godot (the editor: it imports, tests and exports the project) as /usr/local/bin/godot and,
# for each platform named, that platform's export templates - only the files it needs. Every
# download is checked against the SHA512-SUMS.txt of Godot's release. Used by the build workflow;
# works on any Linux x86_64 computer too.
#
#   tools/ci/install_godot.sh 4.7.2 [linux] [windows] [android]
#
# Downloads are kept in $GODOT_DOWNLOADS (default ~/.cache/godot-downloads/<version>).
set -euo pipefail

version="${1:?usage: install_godot.sh VERSION [linux] [windows] [android]}"
shift
base="https://github.com/godotengine/godot/releases/download/${version}-stable"
cache="${GODOT_DOWNLOADS:-$HOME/.cache/godot-downloads}/${version}"
mkdir -p "$cache"

fetch() {
	if [[ ! -s "$cache/$1" ]]; then
		echo "downloading $1"
		wget -q -O "$cache/$1.part" "$base/$1"
		mv "$cache/$1.part" "$cache/$1"
	fi
	if [[ "$1" != SHA512-SUMS.txt ]]; then
		(cd "$cache" && grep -E "  $1\$" SHA512-SUMS.txt | sha512sum -c --quiet -) || {
			echo "checksum of $1 does not match Godot's SHA512-SUMS.txt" >&2
			rm -f "$cache/$1"
			exit 1
		}
	fi
}

fetch SHA512-SUMS.txt
editor="Godot_v${version}-stable_linux.x86_64"
fetch "$editor.zip"
unzip -q -o "$cache/$editor.zip" -d "$cache"
sudo install -m 0755 "$cache/$editor" /usr/local/bin/godot
godot --version

if [[ $# -gt 0 ]]; then
	tpz="Godot_v${version}-stable_export_templates.tpz"
	fetch "$tpz"
	dest="$HOME/.local/share/godot/export_templates/${version}.stable"
	mkdir -p "$dest"
	members=("templates/version.txt")
	for platform in "$@"; do
		case "$platform" in
		linux) members+=("templates/linux_*.x86_64") ;;
		windows) members+=("templates/windows_*_x86_64*.exe") ;;
		android) members+=("templates/android_*") ;;
		*) echo "unknown platform: $platform" >&2; exit 2 ;;
		esac
	done
	unzip -q -o -j "$cache/$tpz" "${members[@]}" -d "$dest"
	ls -l "$dest"
fi
