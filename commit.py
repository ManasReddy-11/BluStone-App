"""Record the initial delivery using Dulwich when Git CLI is unavailable."""
from pathlib import Path
from dulwich import porcelain
from dulwich.repo import Repo

def record():
    repo = Repo('.')
    if len(list(repo.get_walker())) != 1:
        raise RuntimeError('Initial history already recorded')
    who = b'HireLocal Development <development@example.invalid>'
    def save(message, paths):
        porcelain.add(repo, paths=list(map(str, paths)))
        print(porcelain.commit(repo, message=message.encode(), author=who, committer=who))
    save('Define recruitment data model, roles and local deployment settings', [
        '.gitignore', '.env.example', 'docker-compose.yml', 'hire/settings.py',
        'ats/__init__.py', 'ats/models.py', 'ats/guard.py', 'ats/forms.py',
        *Path('ats/migrations').glob('*.py')])
    save('Implement candidate and HR workflows, offline connectors and assessments', [
        *Path('ats').glob('*.py'), *Path('templates').glob('*.html'),
        *Path('templates').glob('*.js'), *Path('hire').glob('*.py')])
    save('Add synthetic demo, retention review and browser regression suite', [
        'demo.cmd', *Path('ats/management').rglob('*.py'), *Path('tests').glob('*.py'),
        'tests/example.csv'])
    save('Document measured checks, dependency inventory, operations and launch gates', [
        'AGENTS.md', 'README.md', 'commit.py', 'scripts/inventory.py', *Path('docs').glob('*.md')])
    print('Tracked files', len(repo.open_index()))
    print(porcelain.status(repo, untracked_files='no'))

if __name__ == '__main__':
    record()