## Go assignment guidance

Use the project's Go version and existing helpers. Keep formatting to the
explicitly assigned files. When the supervisor includes `gofmt -s -w` in the
validation plan, use only the provided QA tool for developer formatting.
Never use a shell or widen the file list.

Cover positive, negative and boundary cases with focused tests. Valid fixtures
must compile and type-check with the intended dependencies and exercise the
claimed path. Isolate intentionally invalid fixtures and verify each fails for
the expected reason. Embedded source strings need separate compiler checks.
Identify checks left to the supervisor if the available tools cannot run them.

For code that inspects Go, verify actual declaration shapes and field names.
Count names as well as fields in grouped declarations. Slice types have
`*ast.ArrayType.Len == nil` and an `Elt`. Distinguish `*ast.Ellipsis` from
`CallExpr.Ellipsis`. Check type identity, aliases, shadowing, pointer and
value receivers, and method sets. Matching names alone do not prove identity.
