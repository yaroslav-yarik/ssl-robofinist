"""Export a source-only monorepo snapshot, preserving the original checkouts."""
import json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.team/ssl-robofinist'
OUT.mkdir(parents=True,exist_ok=True)
paths=set()
for name in ('StrategyTemplate','PAcmaCS'):
    repo=ROOT/name
    listed=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=repo).decode().split('\0')
    for item in listed:
        p=repo/item
        if item and p.is_file() and p.name!='.env' and not p.is_symlink():paths.add(p.relative_to(ROOT))
for folder in ('tools','config','docs','.github'):
    for p in (ROOT/folder).rglob('*'):
        if not p.is_file() or p.is_symlink() or '__pycache__' in p.parts:continue
        if 'references' in p.parts:continue
        if p.suffix not in ('.py','.md','.yaml','.yml','.mjs','.sh','.json') and p.name!='.gitignore':continue
        if 'real-launch' in p.parts:
            if p.name in ('motion-status.json','match-control.json','baseline-selected-game.json','selected-game.json','runtime-tuning.json','ball-tuning-state.json'):continue
            if p.name.startswith(('trial-','ball-cycle-')):continue
        paths.add(p.relative_to(ROOT))
for pattern in ('*.md','*.yaml','Makefile'):
    paths.update(p.relative_to(ROOT) for p in ROOT.glob(pattern) if p.is_file())
manifest=OUT/'EXPORT_MANIFEST.json'
previous=json.loads(manifest.read_text()).get('files',[]) if manifest.exists() else []
for item in previous:
    if Path(item) not in paths:
        dest=OUT/item
        if dest.is_file():dest.unlink()  # only files from our previous export
for item in sorted(paths):
    dest=OUT/item;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/item,dest)
(OUT/'.gitignore').write_text('''PAcmaCS/venv/
StrategyTemplate/.venv/
.runtime/
.team/
runs/
logs/
*.log
*.pyc
__pycache__/
.env
.training.lock
.runner-*.lock
node_modules/
''')
versions={name:subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/name).decode().strip() for name in ('StrategyTemplate','PAcmaCS')}
manifest.write_text(json.dumps({'upstream_revisions':versions,'files':[str(x) for x in sorted(paths)]},indent=2))
(OUT/'UPSTREAM.md').write_text('''# Upstream attribution

StrategyTemplate: https://github.com/SPbUnited-Junior/StrategyTemplate
PAcmaCS: https://github.com/SPbUnited/PAcmaCS

Sources are vendored in this team monorepo with their original LICENSE files.
Original independent repositories and local commit history remain in the development workspace.
Pinned upstream/local revisions are recorded in EXPORT_MANIFEST.json.
Do not push to the organizers' repositories. Team changes use branches and pull requests here.
''')
if not (OUT/'.git').exists():subprocess.run(['git','init','-b','main',str(OUT)],check=True)
print('Team checkout:',OUT,'source files:',len(paths),'bytes:',sum((ROOT/p).stat().st_size for p in paths))
