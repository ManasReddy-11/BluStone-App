"""Report installed metadata for the pinned dependencies without network access."""
from importlib.metadata import metadata
from pathlib import Path
root = Path(__file__).resolve().parents[1]
rows = ['# Dependency inventory', '', 'Local metadata read 2026-12-22. Package sources link to version records. Missing declarations require manual license review. Build and test packages are included in this development lock. No hosted quotas, model training or language guarantees are implied by local library licenses.', '', '|Package|License metadata|', '|---|---|']
for spec in (root/'requirements.txt').read_text().splitlines():
 name,version = spec.split('==')
 meta = metadata(name)
 license = meta.get('License-Expression') or next((x.split(' :: ')[-1] for x in meta.get_all('Classifier',[]) if x.startswith('License ::')),None) or (meta.get('License') or 'Unverified').strip().splitlines()[0][:80]
 rows.append(f'|[{spec}](https://pypi.org/project/{name}/{version}/)|{license}|')
(root/'docs'/'DEPENDENCIES.md').write_text('\n'.join(rows),encoding='utf8')