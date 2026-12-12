#!/usr/bin/env python3
"""rl-tweaker — edits only the five explicitly supported INI keys."""
import os, re, stat, tempfile, subprocess, shutil, sys, json
from pathlib import Path
from datetime import datetime

KEYS = ('AllowPerFrameSleep','AllowPerFrameYield','OneFrameThreadLag','UseVsync','CustomFPS')
HELP = (
    'Allows the engine to sleep during frame waits. Disabling may increase CPU usage and interfere with internal FPS limiting. Effects depend on the game build.',
    'Allows the engine to yield CPU time during frame waits. Changing this may affect CPU utilization and frame pacing; lower latency is not guaranteed.',
    'Allows the rendering thread to run one frame behind the game thread. True may improve throughput; False may reduce latency but also reduce FPS or stability.',
    'Synchronizes frame presentation with the display refresh cycle. True can reduce tearing but add latency. False may introduce tearing. Driver and compositor settings can override behavior.',
    'Custom in-game FPS target. Other game settings and external DXVK or Gamescope limits can affect the effective cap. 162 is a useful test target for a 165 Hz display.'
)
REL = Path('steamapps/compatdata/252950/pfx/drive_c/users/steamuser/Documents/My Games/Rocket League/TAGame/Config/TASystemSettings.ini')

SETTINGS = Path.home()/'.local/share/rl-tweaker/settings.json'

def remembered_path():
    try:
        value=json.loads(SETTINGS.read_text()).get('ini_path')
        if isinstance(value,str) and value and Path(value).is_file():
            return Path(value)
    except (OSError, ValueError, AttributeError):
        pass
    return None

def remember_path(path):
    SETTINGS.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.settings-',dir=SETTINGS.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump({'ini_path':str(Path(path).resolve())},f,indent=2)
            f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,SETTINGS)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def candidates():
    home=Path.home()
    roots=[home/'.local/share/Steam',home/'.steam/steam',home/'.var/app/com.valvesoftware.Steam/data/Steam',Path('/mnt/NVME/SteamLibrary')]
    for root in roots[:]:
        try:
            vdf=(root/'steamapps/libraryfolders.vdf').read_text()
            roots.extend(Path(x.replace('\\\\','\\')) for x in re.findall(r'"path"\s+"([^"]+)"',vdf))
        except OSError: pass
    found=[]
    for root in roots:
        p=root/REL
        if p.is_file() and p.resolve() not in found: found.append(p.resolve())
    return found

def pattern(key):
    return re.compile(rb'(?im)^([ \t]*'+key.encode()+rb'[ \t]*=[ \t]*)([^\r\n;#]*?)([ \t]*(?:[;#][^\r\n]*)?)(?=\r?$)')

def read_values(data):
    result={}
    for key in KEYS:
        matches=list(pattern(key).finditer(data))
        if len(matches)!=1: raise ValueError(f'{key}: expected one entry, found {len(matches)}. No changes made.')
        value=matches[0].group(2).decode('ascii').strip()
        if key!='CustomFPS':
            if value.lower() not in ('true','false'): raise ValueError(f'{key}: unexpected value {value!r}')
            value=value.capitalize()
        result[key]=value
    return result

def update(data, values):
    original=read_values(data)
    for key in KEYS:
        val=values[key]
        if key=='CustomFPS':
            if not re.fullmatch(r'\d+(?:\.\d+)?',val) or not 0<=float(val)<=10000: raise ValueError('CustomFPS must be a number from 0 to 10000.')
        elif val not in ('True','False'): raise ValueError(f'Invalid {key}')
        if val!=original[key]:
            data=pattern(key).sub(lambda m:m.group(1)+val.encode('ascii')+m.group(3),data,count=1)
    if read_values(data)!=values: raise ValueError('Verification of proposed changes failed.')
    return data

DISCLAIMER = (
    'rl-tweaker is a standalone configuration editor. '
    'It is designed to refuse startup or close when protected Rocket League '
    'gameplay is detected or its anti-cheat status cannot be established. '
    'Configuration changes are allowed only while Rocket League is closed. '
    'This is not an official Epic Games, Psyonix or EAC product, and this '
    'safeguard does not guarantee immunity from anti-cheat enforcement.'
)

def game_status(proc=Path('/proc')):
    """Best-effort Linux process inspection; unknown status is restrictive."""
    games=[]
    try:
        entries=list(proc.iterdir())
    except OSError:
        return 'unknown'
    for entry in entries:
        if not entry.name.isdecimal(): continue
        try:
            name=(entry/'comm').read_text().strip().lower()
        except OSError:
            continue
        if name in ('rocketleague.ex','rocketleague.exe','rocketleague'):
            games.append(entry)
    if not games: return 'closed'
    # No authenticated game-reported EAC state is currently available.
    # A launch argument or absent EAC process alone cannot prove EAC is off.
    return 'unknown'

def running():
    return game_status() != 'closed'

def blocked():
    return game_status() not in ('closed','offline')

def backup(path):
    dest=path.with_name(path.name+'.'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bak')
    with dest.open('xb') as f: f.write(path.read_bytes())
    shutil.copystat(path,dest)
    return dest

def mode_for(mode, readonly):
    return mode & ~0o222 if readonly else mode | stat.S_IWUSR

def apply(path, baseline, baseline_mode, values, readonly):
    if running(): raise ValueError('Close Rocket League before applying settings.')
    if path.read_bytes()!=baseline or stat.S_IMODE(path.stat().st_mode)!=baseline_mode:
        raise ValueError('File changed externally. Reload before applying.')
    new=update(baseline,values)
    target_mode=mode_for(baseline_mode,readonly)
    if new==baseline and target_mode==baseline_mode: return None
    dest=backup(path)
    if new==baseline:
        if running(): raise ValueError('Close Rocket League before applying settings.')
        path.chmod(target_mode)
        return dest
    # Atomic replacement avoids temporarily unlocking the original file.
    fd,tmp=tempfile.mkstemp(prefix='.rl-tweaker-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(new); f.flush(); os.fsync(f.fileno())
        shutil.copystat(path,tmp)
        os.chmod(tmp,target_mode)
        if Path(tmp).read_bytes()!=new: raise OSError('Temporary file verification failed')
        if path.read_bytes()!=baseline or stat.S_IMODE(path.stat().st_mode)!=baseline_mode: raise ValueError('File changed during save; reload.')
        if running(): raise ValueError('Close Rocket League before applying settings.')
        os.replace(tmp,path)
        if path.read_bytes()!=new or stat.S_IMODE(path.stat().st_mode)!=target_mode: raise OSError(f'Post-save verification failed; backup: {dest}')
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return dest

def main():
    from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QFileDialog, QMessageBox, QButtonGroup, QFrame, QCheckBox)
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtGui import QIcon, QPixmap
    app=QApplication(sys.argv)
    app.setApplicationName('rl-tweaker')
    app.setApplicationDisplayName('rl-tweaker')
    app.setDesktopFileName('rl-tweaker')
    if blocked():
        print('rl-tweaker: startup blocked; Rocket League is running or its status is unknown.', file=sys.stderr)
        QMessageBox.warning(None,'Anti-cheat safeguard','Close Rocket League before opening rl-tweaker. Its anti-cheat status cannot be verified.')
        return
    icon=Path.home()/'.local/share/rl-tweaker/assets/rl-tweaker.png'
    if not icon.is_file(): icon=Path(__file__).resolve().parent/'assets/rl-tweaker.png'
    if icon.is_file(): app.setWindowIcon(QIcon(str(icon)))
    app.setStyle('Fusion')
    app.setStyleSheet('''QWidget {background:#282a36;color:#f8f8f2;font-size:14px;}
    QPushButton {background:#44475a;border:0;border-radius:5px;padding:8px 12px;}
    QPushButton:hover {border:1px solid #bd93f9;}
    QPushButton:disabled {color:#6272a4;}
    QPushButton#yes:checked {background:#50fa7b;color:#282a36;}
    QPushButton#no:checked {background:#ff5555;color:#282a36;}
    QPushButton#apply {background:#50fa7b;color:#282a36;font-weight:bold;}
    QPushButton#apply:disabled {background:#44475a;color:#6272a4;}
    QPushButton#help {background:transparent;color:#bd93f9;padding:3px 7px;font-weight:bold;}
    QLineEdit {background:#21222c;border:1px solid #44475a;border-radius:4px;padding:7px;}
    QLabel#status {background:#21222c;color:#8be9fd;padding:9px;border-radius:4px;}
    ''')
    win=QWidget(); win.setWindowTitle('rl-tweaker'); win.setMinimumWidth(550)
    layout=QVBoxLayout(win); layout.setContentsMargins(22,18,22,18); layout.setSpacing(12)
    state={'path':None,'data':None,'mode':None}; groups={}; controls=[]
    def button(text, fn, name=None):
        b=QPushButton(text); b.clicked.connect(fn)
        if name: b.setObjectName(name)
        return b
    def rule():
        line=QFrame(); line.setFixedHeight(1); line.setStyleSheet('background:#44475a;'); layout.addWidget(line)
    def help_button(title, msg):
        b=button('?',lambda: QMessageBox.information(win,title,msg),'help'); b.setToolTip(msg); return b
    header=QHBoxLayout()
    if icon.is_file():
        logo=QLabel(); pix=QPixmap(str(icon))
        if not pix.isNull():
            logo.setPixmap(pix.scaled(84,84,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)); header.addWidget(logo)
    titles=QVBoxLayout()
    title=QLabel('rl-tweaker'); title.setStyleSheet('font-size:22px;font-weight:bold;'); titles.addWidget(title)
    subtitle=QLabel('TASystemSettings.ini'); subtitle.setStyleSheet('color:#bd93f9;'); titles.addWidget(subtitle)
    header.addLayout(titles); header.addStretch(); layout.addLayout(header)
    notice=QLabel('Anti-cheat safeguard active • Close Rocket League before editing.'); notice.setWordWrap(True); notice.setToolTip(DISCLAIMER); layout.addWidget(notice)
    layout.addWidget(button('Anti-cheat disclaimer',lambda: QMessageBox.information(win,'Anti-cheat safeguard',DISCLAIMER)))
    pathlabel=QLabel('No file selected'); pathlabel.setWordWrap(True); pathlabel.setStyleSheet('font-size:11px;color:#bfbfbf;'); layout.addWidget(pathlabel)
    rule()
    row=QHBoxLayout(); ro=QCheckBox('READ ONLY'); row.addWidget(ro)
    row.addWidget(help_button('Read Only','Checked removes all Unix write permission bits when Apply Settings is clicked. Unchecked restores owner write permission. File replacement can bypass this protection.')); row.addStretch()
    layout.addLayout(row); controls.append(ro)
    rule()
    for k,h in zip(KEYS,HELP):
        row=QHBoxLayout(); row.addWidget(QLabel(k)); row.addWidget(help_button(k,h)); row.addStretch()
        if k=='CustomFPS':
            fps=QLineEdit(); fps.setFixedWidth(110); fps.setAlignment(Qt.AlignmentFlag.AlignRight); row.addWidget(fps); controls.append(fps)
        else:
            group=QButtonGroup(win); group.setExclusive(True); groups[k]=group
            for i,v in enumerate(('True','False')):
                b=QPushButton(v); b.setCheckable(True); b.setObjectName('yes' if i==0 else 'no'); b.setFixedWidth(75); group.addButton(b,i); row.addWidget(b); controls.append(b)
        layout.addLayout(row)
    presets=QHBoxLayout(); presets.addStretch()
    for v in ('120','144','162','165','240','360'):
        b=button(v,lambda checked=False,v=v:fps.setText(v)); presets.addWidget(b); controls.append(b)
    layout.addLayout(presets); rule()
    status=QLabel('Select configuration file'); status.setObjectName('status'); status.setWordWrap(True)
    def values():
        return {**{k:('True' if g.checkedId()==0 else 'False') for k,g in groups.items()},'CustomFPS':fps.text().strip()}
    def refresh(*_):
        if state['data'] is None: return
        current=not bool(state['mode']&0o222); desired=ro.isChecked()
        dirty=read_values(state['data'])!=values() or current!=desired
        status.setText('Unsaved changes' if dirty else 'Ready • No unsaved changes')
    def error(e):
        status.setText(str(e)); QMessageBox.critical(win,'rl-tweaker',str(e))
    def load(path):
        path=Path(path).resolve(); data=path.read_bytes(); vals=read_values(data); mode=stat.S_IMODE(path.stat().st_mode)
        state.update(path=path,data=None,mode=mode)
        for k,g in groups.items(): g.button(0 if vals[k]=='True' else 1).setChecked(True)
        fps.setText(vals['CustomFPS']); ro.setChecked(not bool(mode&0o222)); state['data']=data
        pathlabel.setText(str(path)); pathlabel.setToolTip(str(path))
        for c in controls: c.setEnabled(True)
        refresh()
    def choose():
        p,_=QFileDialog.getOpenFileName(win,'Select TASystemSettings.ini',str(state['path'].parent if state['path'] else Path.home()),'Rocket League settings (TASystemSettings.ini);;All files (*)')
        if p:
            try:
                load(p)
                remember_path(state['path'])
            except Exception as e: error(e)
    def require_path():
        if state['path'] is None: raise ValueError('Select TASystemSettings.ini first.')
        return state['path']
    def do_backup():
        try: status.setText('Backup: '+backup(require_path()).name)
        except Exception as e: error(e)
    def open_folder():
        try: subprocess.Popen(['xdg-open',str(require_path().parent)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except Exception as e: error(e)
    def reload():
        try: load(require_path())
        except Exception as e: error(e)
    def save():
        try:
            p=require_path(); dest=apply(p,state['data'],state['mode'],values(),ro.isChecked()); load(p)
            status.setText('Saved • Backup: '+dest.name if dest else 'No changes needed')
        except Exception as e: error(e)
    actions=QHBoxLayout()
    for name,fn in [('Backup',do_backup),('Open Folder',open_folder)]:
        b=button(name,fn); actions.addWidget(b); controls.append(b)
    actions.addStretch(); b=button('Apply Settings',save,'apply'); actions.addWidget(b); controls.append(b); layout.addLayout(actions)
    extra=QHBoxLayout(); extra.addWidget(button('Select File',choose)); b=button('Reload',reload); extra.addWidget(b); controls.append(b); extra.addStretch(); layout.addLayout(extra); layout.addWidget(status)
    for g in groups.values(): g.idToggled.connect(refresh)
    fps.textChanged.connect(refresh); ro.toggled.connect(refresh)
    for c in controls: c.setEnabled(False)
    def startup():
        try:
            if len(sys.argv)>1:
                load(Path(sys.argv[1]))
                remember_path(state['path'])
                return
            previous=remembered_path()
            if previous is not None:
                try:
                    load(previous)
                    return
                except (OSError, ValueError):
                    pass
            paths=candidates()
            if len(paths)==1: load(paths[0])
            else: choose()
        except Exception as e: error(e)
    def guard():
        if blocked():
            print('rl-tweaker: closing because Rocket League is running or its status is unknown.',file=sys.stderr)
            app.exit(0)
    monitor=QTimer(win); monitor.setInterval(1000); monitor.timeout.connect(guard)
    win.show(); monitor.start(); QTimer.singleShot(0,startup); sys.exit(app.exec())

if __name__=='__main__': main()
