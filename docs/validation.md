# Validation integrity

Workspace comparisons use bounded local snapshots of relative paths, modes,
regular file contents and symlink spellings. They include existing edits and
untracked or ignored files. They skip Git metadata, Python bytecode cache
directories and the legacy root `.qwen/work` tree. Symlink targets outside
the tree, concurrent changes between snapshots, Git index changes and external
dependencies require independent inspection. No source contents are included
in the digest. Protect the local evidence and treat paths as sensitive.

Limits per scan are 50,000 entries, 256 MiB and a 15-second cooperative
deadline. Unsupported special files, scan errors and detected concurrent
changes stop verification. Use a small dedicated trusted checkout for large
projects. This comparison provides no OS isolation.

The receipt helper authenticates a bounded chain of up to eight developer
events with a fresh per-attempt HMAC key. The signature binds the approved
plan, attempt, event order, times, result and post-check tree digest. It
detects invalid records and cross-attempt replay. It cannot authenticate a
hostile same-user process that can inspect the key, prove that a check is
meaningful or detect every rollback to an earlier valid prefix. Independent
validation and review remain required.

The validation subprocess environment carries HOME, PATH, LANG, LC_ALL and
temporary-directory variables when present. System and global Git configuration
and Git terminal prompts are disabled. Make overrides and ordinary client
credential variables are omitted. Commands can still read local files,
project Git configuration, tool caches and credentials accessible to the user.
Use a trusted environment and isolated execution where appropriate.
