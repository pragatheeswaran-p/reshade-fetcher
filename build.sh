#!/usr/bin/env bash
set -euo pipefail

APP_NAME="reshade-fetcher"
ENTRY_POINT="main.py"
VENV_DIR=".venv"
MANIFEST_FILE=".build-manifest"

clean_build_artifacts() {
echo "==> Cleaning build artifacts & Python caches..."
rm -rf "$VENV_DIR" build dist "${APP_NAME}.spec"
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.py[co]" -delete 2>/dev/null || true
}

clean_hard() {
if [[ ! -f "$MANIFEST_FILE" ]]; then
echo "[ERROR] Missing $MANIFEST_FILE — aborting --clean-hard to prevent accidental deletion."
exit 1
fi

clean_build_artifacts

# Load allowed paths from .build-manifest (ignoring comments & blank lines)
mapfile -t ALLOWED < <(grep -vE '^\s*(#|$)' "$MANIFEST_FILE" | sed 's:/*$::')

is_allowed() {
local target="${1#./}"
for keep in "${ALLOWED[@]}"; do
if [[ "$target" == "$keep" || "$target" == "$keep/"* || "$keep" == "$target/"* ]]; then
return 0
fi
done
return 1
}

UNTRACKED_ITEMS=()
while IFS= read -r -d '' item; do
rel="${item#./}"
[[ "$rel" == "." ]] && continue
if ! is_allowed "$rel"; then
UNTRACKED_ITEMS+=("$rel")
fi
done < <(find . -mindepth 1 -maxdepth 3 -print0 | sort -z)

if [[ ${#UNTRACKED_ITEMS[@]} -eq 0 ]]; then
echo "==> Repository is already completely clean!"
return
fi

echo "==> The following non-manifest items will be permanently removed:"
for item in "${UNTRACKED_ITEMS[@]}"; do
echo "  - $item"
done

if [[ "${1:-}" != "--yes" ]]; then
read -r -p "Proceed with --clean-hard? [y/N]: " confirm
[[ "${confirm,,}" == "y" ]] || { echo "Aborted."; exit 0; }
fi

for item in "${UNTRACKED_ITEMS[@]}"; do
rm -rf "./$item"
done
# Remove any empty directories left behind
find . -mindepth 1 -type d -empty -delete 2>/dev/null || true
echo "==> Hard clean complete."
}

build_app() {
clean_build_artifacts

echo "==> Validating Python syntax..."
python3 -m py_compile "$ENTRY_POINT" reshade_fetcher/*.py

echo "==> Setting up isolated build environment..."
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet pyside6 pyinstaller

echo "==> Compiling standalone Linux executable..."
"$VENV_DIR/bin/pyinstaller" \
        --onefile \
        --windowed \
        --clean \
        --log-level=WARN \
        --add-data "reshade_fetcher/icon.svg:reshade_fetcher" \
        --name "$APP_NAME" \
        "$ENTRY_POINT"

# Remove temporary build directories while keeping dist/reshade-fetcher
rm -rf "$VENV_DIR" build "${APP_NAME}.spec"
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

chmod +x "dist/${APP_NAME}"
echo "==> Build complete: dist/${APP_NAME}"
}

case "${1:-}" in
--clean)
clean_build_artifacts
echo "==> Clean complete."
;;
--clean-hard)
clean_hard "${2:-}"
;;
--install)
build_app
echo "==> Installing to ~/.local/bin and Application Menu..."
"./dist/${APP_NAME}" --install
;;
--help|-h)
echo "Usage: ./build.sh [OPTION]"
echo "  (no args)           Clean previous artifacts and build dist/${APP_NAME}"
echo "  --install           Build and install to ~/.local/bin & Application Menu"
echo "  --clean             Remove dist/, build/, .venv/, *.spec, and __pycache__"
echo "  --clean-hard [--yes] Remove everything not listed in .build-manifest"
;;
"")
build_app
;;
*)
echo "[ERROR] Unknown option: $1 (use --help)"
exit 1
;;
esac
