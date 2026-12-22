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
