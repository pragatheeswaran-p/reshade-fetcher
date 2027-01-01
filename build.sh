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
        echo "[ERROR] Missing $MANIFEST_FILE — aborting --clean-hard."
        exit 1
    fi

    clean_build_artifacts
    mapfile -t ALLOWED < <(grep -vE '^\s*(#|$)' "$MANIFEST_FILE" | sed 's:/*$::')

    is_allowed() {
        local target="${1#./}"
        for keep in "${ALLOWED[@]}"; do
            [[ "$target" == "$keep" || "$target" == "$keep/"* || "$keep" == "$target/"* ]] && return 0
        done
        return 1
    }

    UNTRACKED_ITEMS=()
    while IFS= read -r -d '' item; do
        rel="${item#./}"
        [[ "$rel" == "." ]] && continue
        is_allowed "$rel" || UNTRACKED_ITEMS+=("$rel")
    done < <(find . -mindepth 1 -maxdepth 3 -print0 | sort -z)

    if [[ ${#UNTRACKED_ITEMS[@]} -eq 0 ]]; then
        echo "==> Repository is already clean!"
        return
    fi

    echo "==> Non-manifest items to remove:"
    printf '  - %s\n' "${UNTRACKED_ITEMS[@]}"

    if [[ "${1:-}" != "--yes" ]]; then
        read -r -p "Proceed with --clean-hard? [y/N]: " confirm
        [[ "${confirm,,}" == "y" ]] || { echo "Aborted."; exit 0; }
    fi

    for item in "${UNTRACKED_ITEMS[@]}"; do
        rm -rf "./$item"
    done
    find . -mindepth 1 -type d -empty -delete 2>/dev/null || true
    echo "==> Hard clean complete."
}

build_app() {
    START_TIME=$(date +%s)
    clean_build_artifacts

    echo "==> [1/6] Validating Python syntax..."
    python3 -v -m py_compile "$ENTRY_POINT" reshade_fetcher/*.py 2>&1 | grep -E "compiling|wrote" || true

    echo "==> [2/6] Setting up isolated build environment ($VENV_DIR)..."
    python3 -m venv "$VENV_DIR"
    "$VENV_DIR/bin/pip" install --upgrade pip
    "$VENV_DIR/bin/pip" install pyside6 pyinstaller

    echo "==> [3/6] Generating trimmed onedir PyInstaller spec..."
    cat > "${APP_NAME}.spec" << 'EOF'
# -*- mode: python ; coding: utf-8 -*-

EXCLUDED_MODULES = [
    'tkinter', 'unittest', 'pydoc', 'doctest', 'xmlrpc', 'ftplib', 'imaplib',
    'poplib', 'smtplib', 'telnetlib', 'cgi', 'cgitb', 'turtle', 'sqlite3',
    'email', 'http.server', 'multiprocessing', 'curses', 'pdb', 'profile', 'pstats',
    'unicodedata', '_codecs_cn', '_codecs_hk', '_codecs_iso2022', '_codecs_jp', '_codecs_kr', '_codecs_tw',
    'PySide6.QtNetwork', 'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickWidgets',
    'PySide6.QtOpenGL', 'PySide6.QtOpenGLWidgets', 'PySide6.QtPdf', 'PySide6.QtPdfWidgets',
    'PySide6.QtPrintSupport', 'PySide6.QtSql', 'PySide6.QtTest', 'PySide6.QtXml',
    'PySide6.QtMultimedia', 'PySide6.QtMultimediaWidgets', 'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets', 'PySide6.Qt3DCore', 'PySide6.QtCharts', 'PySide6.QtDataVisualization',
    'PySide6.QtDBus', 'PySide6.QtSensors', 'PySide6.QtSerialPort', 'PySide6.QtPositioning',
]

UNWANTED_BIN_PREFIXES = (
    'libQt6Qml', 'libQt6Quick', 'libQt6Network', 'libQt6OpenGL', 'libQt6Pdf',
    'libQt6Sql', 'libQt6Test', 'libQt6VirtualKeyboard', 'libQt6ShaderTools',
    'libQt6Multimedia', 'libQt6PrintSupport', 'libQt6Xml', 'libQt6DBus',
    'libQt6WaylandEgl', 'libQt6WlShell', 'libsqlite3', 'libcrypto',
    'libqwebp', 'libqtiff', 'libqjp2', 'libqgif', 'libqicns', 'libqico', 'libqtga', 'libqwbmp',
)

UNWANTED_DATA_DIRS = (
    'PySide6/translations', 'PySide6/Qt/translations',
    'PySide6/Qt/plugins/sqldrivers', 'PySide6/Qt/plugins/multimedia',
    'PySide6/Qt/plugins/printsupport', 'PySide6/Qt/plugins/tls',
    'PySide6/Qt/plugins/networkinformation', 'PySide6/Qt/plugins/qmltooling',
    'PySide6/Qt/plugins/sceneparsers', 'PySide6/Qt/plugins/geometryloaders',
    'PySide6/Qt/plugins/egldeviceintegrations', 'PySide6/Qt/plugins/wayland-decoration-client',
    'PySide6/Qt/plugins/wayland-graphics-integration', 'PySide6/Qt/plugins/platforminputcontexts',
)

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('reshade_fetcher/icon.svg', 'reshade_fetcher')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
)

a.binaries = [
    b for b in a.binaries
    if not any(b[0].split('/')[-1].startswith(p) for p in UNWANTED_BIN_PREFIXES)
]
a.datas = [
    d for d in a.datas
    if not any(d[0].replace('\\', '/').startswith(p) for p in UNWANTED_DATA_DIRS)
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='reshade-fetcher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=True,
    upx=False,
    name='reshade-fetcher-dir',
)
EOF

    echo "==> [4/6] Building onedir bundle with PyInstaller..."
    "$VENV_DIR/bin/pyinstaller" --clean --log-level=INFO "${APP_NAME}.spec"

    echo "==> [5/6] Stripping debug symbols from shared libraries..."
    SO_COUNT=$(find "dist/${APP_NAME}-dir" -type f -name "*.so*" | wc -l)
    echo "    -> Stripping $SO_COUNT shared libraries..."
    find "dist/${APP_NAME}-dir" -type f -name "*.so*" -exec strip --strip-unneeded {} + 2>/dev/null || true
    UNCOMPRESSED_SIZE=$(du -sh "dist/${APP_NAME}-dir" | cut -f1)
    echo "    -> Uncompressed runtime size: $UNCOMPRESSED_SIZE"

    echo "==> [6/6] Compressing runtime with XZ (-9e -T0)..."
    PAYLOAD_TAR="dist/payload.tar.xz"
    tar -C "dist/${APP_NAME}-dir" -cf - . | xz -9e -v -T0 > "$PAYLOAD_TAR"
    HASH=$(sha256sum "$PAYLOAD_TAR" | cut -c1-16)
    echo "    -> Payload SHA256 prefix: $HASH"

    cat > "dist/${APP_NAME}" << EOF
#!/usr/bin/env bash
set -e
CACHE_DIR="\${XDG_CACHE_HOME:-\$HOME/.cache}/reshade-fetcher-runtime/${HASH}"
BIN="\${CACHE_DIR}/${APP_NAME}"
if [[ ! -x "\$BIN" ]]; then
    rm -rf "\${XDG_CACHE_HOME:-\$HOME/.cache}/reshade-fetcher-runtime"
    mkdir -p "\$CACHE_DIR"
    ARCHIVE_LINE=\$(awk '/^__ARCHIVE_BELOW__/ {print NR + 1; exit 0;}' "\$0")
    tail -n+"\$ARCHIVE_LINE" "\$0" | tar -xJf - -C "\$CACHE_DIR"
    chmod +x "\$BIN"
fi
export SELF_EXECUTABLE="\$(readlink -f "\$0")"
exec "\$BIN" "\$@"
__ARCHIVE_BELOW__
EOF

    cat "$PAYLOAD_TAR" >> "dist/${APP_NAME}"
    rm -rf "dist/${APP_NAME}-dir" "$PAYLOAD_TAR" "$VENV_DIR" build "${APP_NAME}.spec"
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

    chmod +x "dist/${APP_NAME}"
    (cd dist && sha256sum "$APP_NAME" > "${APP_NAME}.sha256")

    ELAPSED=$(( $(date +%s) - START_TIME ))
    FINAL_SIZE=$(du -h "dist/${APP_NAME}" | cut -f1)
    echo "==> Build complete in ${ELAPSED}s: dist/${APP_NAME} (${FINAL_SIZE})"
    echo "    -> Checksum saved to: dist/${APP_NAME}.sha256"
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
        echo "  (no args)           Clean previous artifacts and build compressed dist/${APP_NAME}"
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
