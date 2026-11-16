import csv
from pathlib import Path
import subprocess
import sys

SCRIPT = Path(__file__).parents[1] / 'scripts' / 'import_aggregate_csv.py'


def test_importer_rejects_person_level_columns(tmp_path):
    path = tmp_path / 'bad.csv'
    path.write_text('area_code,layer,category_code,period_start,period_end,numerator,denominator,rate,victim_name\n')
    result = subprocess.run([sys.executable, str(SCRIPT), str(path), '--boundary-set-id', 'x', '--name', 'n', '--publisher', 'p', '--source-url', 'https://example.invalid', '--licence', 'test', '--collection-period', '2025', '--publication-date', '2026-01-01', '--version', 'v1', '--reliability-notes', 'source reliability', '--limitations', 'test'], text=True, capture_output=True)
    assert result.returncode != 0
    assert 'Person-level or extra fields are rejected' in result.stderr
