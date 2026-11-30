# Legacy (pre-application) operational files - immutable test fixture

Exact bytes of the 14 operational ROS files as they were before the approved CAD-to-ROS candidate
was applied (commit 32a2642). Each file's SHA-256 equals the `base_sha256` recorded for it in the
historical approval manifest `hardware/geometry/candidate/approval_manifest.yaml` (approval
eb6a6e2b...aa6b); `tests/test_fixture_baselines.py` enforces that. The four files the candidate
created are absent here by definition. Used by `conftest.legacy_repo` together with the unchanged
parts of the repository to reconstruct the legacy architecture in a temporary directory. Do not edit.
