#!/usr/bin/env bash
# Builds the add-on's download for each platform, the race fitter built inside it (blendshi/fitter/), into dist/:
#   scripts/package.sh <blender> [<platform>...]      platforms: windows-x64 linux-x64 macos-arm64 macos-x64 (default: all)
# Needs the .NET SDK fitter/global.json names and the engine submodule (git submodule update --init).
set -euo pipefail
blender=$1; shift
platforms=("${@:-windows-x64 linux-x64 macos-arm64 macos-x64}")
read -ra platforms <<< "${platforms[*]}"
root=$(cd "$(dirname "$0")/.." && pwd)
version=$(sed -n 's/^version = "\(.*\)"/\1/p' "$root/blendshi/blender_manifest.toml")
mkdir -p "$root/dist"
for platform in "${platforms[@]}"; do
  case $platform in
    windows-x64) rid=win-x64 ;; linux-x64) rid=linux-x64 ;; macos-arm64) rid=osx-arm64 ;; macos-x64) rid=osx-x64 ;;
    *) echo "Unknown platform $platform" >&2; exit 1 ;;
  esac
  stage=$(mktemp -d)
  cp -r "$root/blendshi" "$stage/blendshi"
  rm -rf "$stage/blendshi/fitter"
  find "$stage/blendshi" -name __pycache__ -prune -exec rm -rf {} +
  dotnet publish "$root/fitter/RaceImport/RaceImport.csproj" -c Release -r "$rid" --self-contained -p:PublishSingleFile=true \
    -p:EnableCompressionInSingleFile=true -p:DebugType=none -p:GenerateDocumentationFile=false -o "$stage/blendshi/fitter" --nologo -v q
  rm -f "$stage/blendshi/fitter/"*.xml
  python3 - "$stage/blendshi/blender_manifest.toml" "$platform" <<'PY'
import sys
path, platform = sys.argv[1:]
text = open(path).read().replace('\nblender_version_min', f'\nplatforms = ["{platform}"]\nblender_version_min', 1)
open(path, 'w').write(text)
PY
  "$blender" --factory-startup --command extension build --source-dir "$stage/blendshi" \
    --output-filepath "$root/dist/blendshi-$version-$platform.zip"
  rm -rf "$stage"
done
