---
name: Publishing working directory
description: Different command working directories in Preview and publishing for the Python app.
---

Production build/run commands execute from the project root; managed Preview commands execute from the artifact directory.

**Why:** Publishing failed to find the Python requirements when production reused Preview's two-level parent-relative paths. The publishing build log confirmed that those paths were resolved from the root.

**How to apply:** Keep root-relative Python paths in production commands and artifact-relative paths in Preview commands. When changing entry points, validate each command from its actual working directory rather than copying one command between environments.

Install build-time Python dependencies into the project library directory, not the Nix-managed system interpreter.

**Why:** Both plain `pip` and `python -m pip` failed with externally-managed-environment protection when no installation target was supplied.

**How to apply:** Supply `--target .pythonlibs/lib/python3.11/site-packages` for this Python 3.11 project; keep the target aligned with the runtime if upgrading Python. Do not bypass the protection with `--break-system-packages`.

Explicitly disable pip user installation when installing into a target directory.

**Why:** The publishing environment rejected the target install with `Can not combine '--user' and '--target'`, despite the same command passing in Preview's environment.

**How to apply:** Use `PIP_USER=0 python -m pip install --target ...` to override an inherited user-install setting and bypass wrapper-added options without ignoring package-registry settings. Include the conflicting user-install setting when testing future build-command changes.
