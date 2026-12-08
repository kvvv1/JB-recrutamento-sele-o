"""Keep Eventlet patching inside a child process, isolated from threaded tests."""
import os
import subprocess
import sys
from pathlib import Path

import pytest


def test_complete_ticket_creation_with_enabled_trigger():
    if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
        pytest.skip('An isolated validation database is required.')
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, str(root / 'scripts/validate_ticket_creation.py')],
                            cwd=root, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'TICKET_CREATE_OK' in result.stdout
