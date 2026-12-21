#!/usr/bin/env python3
"""Validate Agent Skills spec compliance for skills/*/SKILL.md."""
import re, sys
import yaml
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
name_re = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
path_re = re.compile(r'^(\.\./)?([a-z0-9-]+/)?(scripts|references|templates|docs)/[A-Za-z0-9_./-]+$')
errors = []
skills = sorted((ROOT / 'skills').glob('*/SKILL.md'))
if not skills:
    print('no skills found'); sys.exit(1)
for f in skills:
    name = f.parent.name
    text = f.read_text(encoding='utf-8')
    if not text.startswith('---'):
        errors.append(f'{name}: missing frontmatter'); continue
    try:
        meta = yaml.safe_load(text.split('---', 2)[1])
    except yaml.YAMLError as exc:
        errors.append(f'{name}: frontmatter is not valid YAML ({exc.__class__.__name__})'); continue
    if not isinstance(meta, dict):
        errors.append(f'{name}: frontmatter must be a YAML mapping'); continue
    desc = meta.get('description')
    if meta.get('name') != name:
        errors.append(f'{name}: name must equal dirname')
    elif not name_re.match(name) or not (1 <= len(name) <= 64):
        errors.append(f'{name}: bad name format/length')
    if not isinstance(desc, str) or not (1 <= len(desc.strip()) <= 1024):
        errors.append(f'{name}: description must be 1-1024 chars')
    body = text.split('---', 2)[2]
    if len(body.strip().splitlines()) > 500:
        errors.append(f'{name}: body > 500 lines')
    if 'Token budget' not in body:
        errors.append(f'{name}: missing "Token budget" statement')
    if 'Quality gate' not in body:
        errors.append(f'{name}: missing "Quality gate" statement')
    # Self-containment: an installed skill ships only its own directory, so every
    # path it cites must resolve there, in a sibling skill, or (when the skill
    # declares `requires-repo: true`) in a clone of this repo.
    needs_repo = str((meta.get('metadata') or {}).get('requires-repo', '')).lower() == 'true'
    for span in re.findall(r'`([^`\n]+)`', body):
        for tok in span.split():
            tok = tok[2:] if tok.startswith('./') else tok
            if not path_re.match(tok):
                continue
            roots = [f.parent, ROOT / 'skills'] + ([ROOT] if needs_repo else [])
            if not any((r / tok).exists() for r in roots):
                errors.append(f'{name}: cites `{tok}`, which is not shipped with the skill')
for s in skills:
    print(f'ok {s.parent.name}')
if errors:
    print('\nERRORS:'); [print(' -', e) for e in errors]; sys.exit(1)
print(f'\n{len(skills)} skills valid')
