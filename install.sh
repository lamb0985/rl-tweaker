#!/usr/bin/env bash
set -u
LOG=$(mktemp /tmp/rl-tweaker-install.XXXXXX.log) || exit 1
(
set -Eeuo pipefail
ROOT="$HOME/.local/share/rl-tweaker"
PYTHON="$ROOT/venv/bin/python"
BASE=https://raw.githubusercontent.com/lamb0985/rl-tweaker/main
STAGE=$(mktemp -d)
trap 'rm -rf -- "$STAGE"' EXIT
download() {
 if command -v curl >/dev/null; then curl -fSL --retry 2 "$1" -o "$2"
 elif command -v wget >/dev/null; then wget -O "$2" "$1"
 else echo "ERROR: curl or wget required"; return 1; fi
}
echo "=== ROCKET LEAGUE TWEAKER INSTALLER ==="
download "$BASE/rl-tweaker.py" "$STAGE/rl-tweaker.py"
download "$BASE/assets/rl-tweaker.png" "$STAGE/rl-tweaker.png"
download "$BASE/requirements.txt" "$STAGE/requirements.txt"
mkdir -p "$ROOT"
if [ -x "$PYTHON" ] && "$PYTHON" -c 'import sys; assert sys.version_info[:2]==(3,13); from PySide6.QtWidgets import QApplication'; then
 echo "PASS: Existing Python environment reused."
else
 if [ -e "$ROOT/venv" ]; then echo "ERROR: Existing incompatible environment retained; repair before retrying."; exit 1; fi
 if command -v uv >/dev/null; then UV=$(command -v uv)
 elif [ -x "$HOME/.local/bin/uv" ]; then UV="$HOME/.local/bin/uv"
 elif [ -x "$ROOT/bin/uv" ]; then UV="$ROOT/bin/uv"
 else
  download https://astral.sh/uv/install.sh "$STAGE/uv.sh"
  UV_INSTALL_DIR="$ROOT/bin" UV_NO_MODIFY_PATH=1 sh "$STAGE/uv.sh"
  UV="$ROOT/bin/uv"
 fi
 export UV_PYTHON_INSTALL_DIR="$ROOT/python" UV_CACHE_DIR="$ROOT/cache"
 "$UV" python install 3.13 --no-bin
 "$UV" venv --python 3.13 "$ROOT/venv"
 "$UV" pip install --python "$PYTHON" -r "$STAGE/requirements.txt"
 "$UV" pip check --python "$PYTHON"
fi
"$PYTHON" - "$STAGE" <<'PY'
import ast, os, runpy, shlex, shutil, subprocess, sys, tempfile
from pathlib import Path
from datetime import datetime
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
home=Path.home()
root=home/'.local/share/rl-tweaker'
stage=Path(sys.argv[1])
source=(stage/'rl-tweaker.py').read_bytes()
png=(stage/'rl-tweaker.png').read_bytes()
ast.parse(source)
img=QImage.fromData(png)
assert not img.isNull() and img.width()==512 and img.height()==512
print('PASS: Python syntax and PNG validation')
m=runpy.run_path(str(stage/'rl-tweaker.py'))
save=m['remember_path']; restore=m['remembered_path']
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    save.__globals__['SETTINGS']=p/'settings.json'
    a=p/'Steam Test.ini'; b=p/'Heroic Test.ini'
    data=b'AllowPerFrameSleep=True\nAllowPerFrameYield=False\nOneFrameThreadLag=True\nUseVsync=False\nCustomFPS=158\nOtherSetting=keep\n'
    a.write_bytes(data); b.write_bytes(data)
    assert restore() is None
    save(a); assert restore()==a
    save(b); assert restore()==b
    vals=m['read_values'](data); vals['CustomFPS']='162'
    assert m['update'](data,vals)==data.replace(b'CustomFPS=158',b'CustomFPS=162')
    assert a.read_bytes()==b.read_bytes()==data
    b.unlink(); assert restore() is None
    (p/'settings.json').write_text('invalid JSON'); assert restore() is None
with tempfile.TemporaryDirectory() as d:
    proc=Path(d)
    assert m['game_status'](proc)=='closed'
    (proc/'123').mkdir()
    (proc/'123/comm').write_text('RocketLeague.ex\n')
    assert m['game_status'](proc)=='unknown'
    assert m['game_status'](proc/'missing')=='unknown'
print('PASS: Game detection and conservative safeguard tests')
print('PASS: Persistence and INI regression tests')
os.environ['QT_QPA_PLATFORM']='offscreen'
qt=QApplication([])
print('PASS: Qt initialization')
app=root/'app/rl-tweaker.py'
icon=root/'assets/rl-tweaker.png'
wrapper=home/'.local/bin/rl-tweaker'
menu=home/'.local/share/applications/rl-tweaker.desktop'
desktop=home/'Desktop'
try:
    val=subprocess.check_output(['xdg-user-dir','DESKTOP'],text=True).strip()
    if val: desktop=Path(val)
except (OSError,subprocess.SubprocessError): pass
entry='[Desktop Entry]\nName=Rocket League Tweaker\nComment=Edit Rocket League performance settings\nExec="'+str(wrapper)+'" %f\nIcon='+str(icon)+'\nTerminal=false\nType=Application\nCategories=Game;\nStartupNotify=true\n'
launcher='#!/usr/bin/env bash\nexec '+shlex.quote(str(root/'venv/bin/python'))+' '+shlex.quote(str(app))+' "$@"\n'
changes={app:(source,0o755),icon:(png,0o644),wrapper:(launcher.encode(),0o755),menu:(entry.encode(),0o644)}
if desktop.is_dir() and desktop!=home: changes[desktop/'rl-tweaker.desktop']=(entry.encode(),0o755)
if (home/'Desktop/rl-tweaker.desktop').is_file(): changes[home/'Desktop/rl-tweaker.desktop']=(entry.encode(),0o755)
settings=root/'settings.json'
before=settings.read_bytes() if settings.is_file() else None
backup=root/'backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
backup.mkdir(parents=True,exist_ok=False)
existing={}
for i,p in enumerate(changes):
    if p.is_symlink(): raise RuntimeError('Refusing to overwrite symlink: '+str(p))
    if p.exists():
        dest=backup/f'{i}-{p.name}'; shutil.copy2(p,dest); existing[p]=dest
        print('Backup:',p,'->',dest)
if before is not None: shutil.copy2(settings,backup/'settings.json')
def atomic(p,data,mode):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.rl-tweaker-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp,mode); os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
done=[]
try:
    for p,(data,mode) in changes.items():
        atomic(p,data,mode); done.append(p)
        assert p.read_bytes()==data
        print('Installed:',p)
    assert (settings.read_bytes() if settings.is_file() else None)==before
except Exception:
    for p in reversed(done):
        if p in existing: shutil.copy2(existing[p],p)
        else: p.unlink(missing_ok=True)
    print('ERROR: Application files rolled back')
    raise
print('PASS: Application, icon, launchers and saved settings verified')
print('Backups:',backup)
PY
if command -v kbuildsycoca6 >/dev/null; then kbuildsycoca6 || echo "WARNING: KDE cache refresh failed"; fi
echo "=== INSTALL COMPLETE ==="
) 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
printf '\nExit code: %s\nLog: %s\n' "$RC" "$LOG" | tee -a "$LOG"
if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-copy >/dev/null && wl-copy < "$LOG"; then echo "SUCCESS: Output copied using Wayland."
elif [ -n "${DISPLAY:-}" ] && command -v xclip >/dev/null && xclip -selection clipboard < "$LOG"; then echo "SUCCESS: Output copied using xclip."
elif [ -n "${DISPLAY:-}" ] && command -v xsel >/dev/null && xsel --clipboard --input < "$LOG"; then echo "SUCCESS: Output copied using xsel."
elif command -v pbcopy >/dev/null && pbcopy < "$LOG"; then echo "SUCCESS: Output copied using pbcopy."
elif command -v clip.exe >/dev/null && clip.exe < "$LOG"; then echo "SUCCESS: Output copied using Windows clipboard."
elif [ -t 1 ] && command -v base64 >/dev/null; then printf '\033]52;c;%s\a' "$(base64 < "$LOG" | tr -d '\n')"; echo "WARNING: OSC52 attempted; clipboard success unverified. Log: $LOG"
else echo "ERROR: Clipboard transfer failed. Full log: $LOG"; fi
exit "$RC"
