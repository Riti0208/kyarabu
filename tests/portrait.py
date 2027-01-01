"""Exercise the normal creator path with separate entrance and selection artwork."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
from PIL import Image, ImageDraw

plugin = Path(__file__).resolve().parents[1]
scripts = plugin / 'skills/create-fighter/scripts'
sys.path.insert(0, str(scripts))
import kyara

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    fighter = root / 'fighter'
    (fighter / 'images').mkdir(parents=True)
    base = dict(scale=50, moves={}, poses={'idle': 'idle', 'entrance': 'entrance'}, images={})
    manifest = fighter / 'character.json'
    manifest.write_text(json.dumps(base))
    source = root / 'select.png'
    image = Image.new('RGBA', (900, 1200))
    ImageDraw.Draw(image).ellipse((90, 60, 810, 1140), fill='red')
    image.save(source)
    for scale in (38, 50, 75):
        base['scale'] = scale
        manifest.write_text(json.dumps(base))
        subprocess.run([sys.executable, scripts / 'sprites.py', 'art', source, fighter, 'portrait'], check=True)
        data = json.loads(manifest.read_text())
        assert data['poses'] == {**base['poses'], 'portrait': 'portrait'}
        png = (fighter / 'images/portrait.png').read_bytes()
        assert not kyara.png_error(png)
        alpha = kyara.alpha_of(png)
        assert max(alpha.shape) <= 512 and not alpha[0].any() and not alpha[-1].any()
        trace = kyara.Trace(alpha, data['images']['portrait']['origin'], scale)
        errors = []
        kyara.check_art('portrait', alpha, trace, trace.area, scale, errors)
        assert not errors, errors
print('portrait OK')

# 手順4b。まだ割り当てていない画像があっても比較でき、検査と梱包は拒否する。
with TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'images').mkdir()
    draft = json.loads((scripts.parent / 'references/hayate.json').read_text(encoding='utf-8'))
    draft['images']['pending'] = {'origin': [32, 64]}
    (folder / 'character.json').write_text(json.dumps(draft), encoding='utf-8')
    for name in draft['images']:
        image.resize((64, 80)).save(folder / 'images' / (name + '.png'))
    cli = [sys.executable, scripts / 'kyara.py']
    out = folder / 'preview.png'
    subprocess.run([*cli, 'preview', folder, '--selection', '-o', out], check=True)
    with Image.open(out) as board:
        assert board.width > board.height
    for command in ('check', 'pack'):
        result = subprocess.run([*cli, command, folder, '-o', folder / 'draft.kyara'], capture_output=True)
        assert result.returncode and b'pending' in result.stdout + result.stderr
    assert not (folder / 'draft.kyara').exists()
print('draft selection OK')
