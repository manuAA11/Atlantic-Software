"""Synchronize the additive access-history upgrade and compatibility helpers."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = '20261207004343_access_history_reason.sql'

def synchronize():
    source = ROOT / 'common/access_history.sql'
    shutil.copyfile(source, ROOT / 'supabase/migrations' / MIGRATION)
    for edition in ROOT.glob('GymSoft_*'):
        shutil.copyfile(source, edition / 'ACTUALIZAR_MOTIVO_ACCESO.sql')
        shutil.copyfile(source, edition / 'supabase/migrations' / MIGRATION)
        shutil.copyfile(ROOT / 'common/gym_time.py', edition / 'gym_time.py')
        for name in ('access_history.mjs', 'client_notes_ui_smoke.py'):
            shutil.copyfile(ROOT / 'common' / name, edition / 'tests' / name)

if __name__ == '__main__': synchronize()
