---
name: Streamlit watcher scope
description: Why this workspace avoids recursive event watching and quotes exclusion globs.
---

Use polling for Preview source changes and no file watching in production.

**Why:** Streamlit's event watcher schedules recursive watches on a source file's parent directory. Module folder exclusions alone do not prune that recursive watch, so a root-level app can still receive dependency and generated-data events.

**How to apply:** Keep watcher options in startup configuration, before the app executes. Preserve exclusions for non-app trees when adding dependencies or scaffolding; do not add recursive watch folders for generated data.

Quote glob patterns in managed workflow command strings.

**Why:** Artifact argument arrays were rendered into a shell command without preserving glob quoting; a literal exclusion glob expanded to a matching scaffolding directory before Streamlit received it.

**How to apply:** Use explicitly quoted glob arguments in the command string and inspect the running process arguments after changing watcher exclusions.
