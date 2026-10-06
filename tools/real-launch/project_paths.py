"""Locate the team monorepo without depending on one developer's home."""
import os
from pathlib import Path


def project_root():
    override = os.environ.get('ROBOCUP_PROJECT')
    return Path(override).expanduser().resolve() if override else Path(__file__).resolve().parents[2]
