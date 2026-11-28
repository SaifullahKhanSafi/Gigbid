"""Resolve repository-owned data independently of how installed entrypoints start."""

import os
from pathlib import Path


def project_root(module_file):
    configured = os.getenv("GIGBID_ROOT")
    if configured:
        root = Path(configured).expanduser()
        if not root.is_absolute():
            raise RuntimeError("GIGBID_ROOT must be an absolute project directory")
        root = root.resolve()
    else:
        root = Path(module_file).resolve().parents[1]
    required = ("agent/config.yaml", "data/policy_pack/local_policy.yaml")
    if any(not (root / name).is_file() for name in required):
        raise RuntimeError(
            "Cannot locate GigBid configuration/data. Set GIGBID_ROOT to the absolute checkout directory (Docker: /app)."
        )
    return root
