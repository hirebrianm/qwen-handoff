# Preparing Qwen Code for supervised development

Already using Qwen Code? Keep your setup and ask Codex for a
[read-only readiness assessment](../README.md#check-readiness).
You can do this before choosing a project. If you are new to Qwen Code,
choose a trusted installation method from the
[official quickstart](https://qwenlm.github.io/qwen-code-docs/en/users/quickstart/).
Set up an approved model and provider in Qwen Code when you want to delegate.
[Provider examples](providers.md) are optional.

## Required for delegation

Handoff runs on Linux with Python 3.10+ or macOS with Python 3.13+.
Check [host prerequisites](installation.md), including the Python bindings,
Git and local directory locking. The native client has its own installation
requirements. Use a trusted executable and absolute PATH entries outside
the checkout. Handoff needs no particular hardware or model family.

The [runner](../skill/scripts/run.py) uses one
[headless invocation](https://qwenlm.github.io/qwen-code-docs/en/users/features/headless/)
per worker attempt from the checkout root. Check the selected launcher for these interfaces.

| Interface | What the runner needs |
| --- | --- |
| `--model`, `-p` and text on stdin | Select the requested model and deliver the assignment |
| `--output-format stream-json --include-partial-messages` | Receive startup, progress, tool and completion events |
| `--json-schema` | Receive a final `structured_result` with a status and summary |
| `--append-system-prompt` | Keep the fixed completion rule outside compressible task history |
| `--max-wall-time` | Pass remaining seconds when the operator sets an explicit `--limit` |

Check package metadata and version-matched option definitions first.
Even `--help` and `--version` can involve launcher code, environment files or
caches. Leave unknown behavior unverified during read-only checks.

**Version evidence.** Disposable trials ran Qwen Code 0.30.6 and 0.32.0 with
scripted loopback responses. These trials do not establish live
compatibility with your selected model, provider or checkout.
Both versions delivered the appended rule. In 0.32.0 the main request kept
the rule, project instructions and completion tool after automatic
compaction. The cache-sharing summary request inherited the same system
prompt and tools with a native directive to summarize without tool calls.
Cold and dedicated summaries used separate instructions without the tool.
An attempted tool call during shared summarization triggered native
fallback to a separate summary request. Models can still omit the final call.

## Choose a suitable model and provider

Confirm where your prompts, source and tool results may go before sharing
them. Check the intended account, endpoint and exact model ID for this
assignment. See [selection rules](cli.md#selection-rules). A configured ID
or model listing cannot establish authentication, availability or reliable
tool calls. A development trial should exercise native tools and the final
[structured output](https://qwenlm.github.io/qwen-code-docs/en/users/features/structured-output/)
with the selected combination.

**Recommended.** Match the context window to what the endpoint serves.
Leave room for project instructions, tool results and generation. Keep
briefs focused. A context window alone tells you little about output limits.

**Optional.** Some models expose reasoning effort, a thinking token budget
or both. Effort expresses intensity. A token budget requests a token
allocation. They are not interchangeable. Support, interpretation and
interaction with sampling settings vary by model, provider and client
implementation. Check the relevant
[provider documentation](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/)
before tuning. Handoff requires no reasoning setting.

## Optional tuning for Qwen Code 0.32.0

These settings are optional. Doctor gives a reminder without probing the
provider or resolving native configuration. Check the actual version, wire
protocol, selected route and trusted workspace overrides before changing
anything. Start with the smallest change supported by observed failures.
Keep the prior values for rollback. Test in a new disposable session.

For the OpenAI-compatible Chat Completions path, use the existing selected
`modelProviders.openai[]` entry in Qwen Code's user `settings.json`
(normally `~/.qwen/settings.json`). Its `generationConfig` fields take
precedence over matching `model.generationConfig` fields. Merge existing
object values carefully, especially `extra_body`. Workspace trust, managed
policy, launch environment and alternative providers can change applicability.

### Large prompts and streaming

1. If the endpoint explicitly supports prompt progress, try
   `"extra_body": {"return_progress": true}` inside the selected
   `generationConfig`. The default adapter forwards `return_progress` at
   the request top level. Unsupported providers might ignore or reject it.
   Confirm the server flushes JSON events frequently enough through any
   intermediaries. Avoid enabling this globally across providers.
2. For a delay before response headers, review `timeout` (adapter default
   120000 ms). The route wins over `QWEN_CODE_API_TIMEOUT_MS`, then the
   model setting, then the default. A streaming SDK request can finish
   connecting long before content arrives. Setting zero effectively
   disables this bound. Keep a finite connection and response budget.
3. For silent streams, size `streamIdleTimeoutMs` above measured legitimate
   gaps, including cold starts and contention. An explicit setting wins
   over `QWEN_STREAM_IDLE_TIMEOUT_MS`, then the 240000 ms default. The
   same guard applies before and after the first token. A longer gap
   allowance delays detection of a dead stream.
4. Keep the independent upstream wait cap by default.
   `QWEN_STREAM_MAX_LIFETIME_MS` defaults to 1800000 ms. While positive,
   Chat Completions also requires 3000 content characters per 900000 ms
   of upstream wait. The test runs on chunk arrival, including a late
   first chunk. Prompt progress contributes no characters. Raising the cap
   alone cannot extend that window. Zero disables **both** safeguards.
   Only consider that tradeoff for demonstrated stalls with independent
   finite supervision. Scope the environment to the intended launches.
   User `env` affects standalone sessions too. The normal OpenAI settings
   resolver omits `streamMaxLifetimeMs` from its field list.
5. Qwen's default OpenAI adapter sets SDK `maxRetries` to 3. Review it against duplicate
   work, rate limits and latency. Native bounded requests may disable SDK
   retries. Zero still allows Qwen's separate stream recovery, continuation
   and replay. Handoff corrections and recoveries are separate launches.

In a disposable 0.32.0 trial with a 650 ms idle timeout, eight JSON
`prompt_progress` chunks spaced 200 ms apart kept a stream alive through
1.6 seconds without content. Silence and SSE comments triggered inactivity
and a retry. A 990 ms lifetime cap still fired with progress. The SDK
yields these JSON objects to the idle guard before content conversion.
The client exposed neither the progress counters nor provider prompt timing
in headless output or the worker measurement file.

**Handoff remains independently bounded.** Provider progress cannot refresh
its [activity clock](safeguards.md#liveness-and-evidence). The default
1800-second idle limit can interrupt a single productive prefill even with
an active stream. Handoff can credit attributable completed requests.
In a synthetic 0.32.0 stream, advancing progress kept inference alive
but five minutes without converted response chunks expired the separate
logging span. The request succeeded with usage and no API-response record.
Changing the native stream idle timeout does not change that timer.
Review the existing warning, idle and deadline budgets together.
Prefer reducing prompt size or contention when feasible.

### Context and compaction

Set `generationConfig.contextWindowSize` to the actual usable per-request
capacity including generation. Model lookup or a generic default can
disagree with the loaded endpoint. An inflated window can cause rejection.
An undersized window causes earlier summarization and potential detail loss.

Top-level `context.autoCompactThreshold` is a fraction (0.01 to 1, default
0.85). Lower it when late compression leaves too little room, and check
summary quality and repeated processing cost. It is an upper bound. The
client also considers a 20000-token summary reserve, 13000-token buffer,
optional `context.autoCompactTokenLimit` and reactive recovery. Crossing
the threshold proves neither dispatch nor success.

Leave top-level `compactionModel` unset to use the main route, which can
reuse a warmed prefix. `fastModel` is independent. A dedicated selector
such as `openai:summary-model` requires approval to send history there,
compatible streaming and enough context for the slimmed history, system
instruction and a fixed 20000-token reserve. A smaller declared window
forces a return to the main model before output clamping. The client can
reduce individual inputs but does not split arbitrarily long histories
into a series of summaries. Verify cold latency, memory, concurrent load
and retention of decisions and counterexamples before switching.

## Review native access

Qwen Code owns tools, permissions, hooks and approval modes. An interactive
session may offer confirmation where a headless run cannot. In 0.32.0,
headless text input can require explicit shell authorization even in Auto
mode. Streaming **output** leaves that input mode unchanged. Editing a file
and creating one can also require different permissions.

Review the intended checkout and its commands before deciding whether to
trust it. [Folder trust](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/trusted-folders/)
can affect which workspace settings load. A permissive
[approval mode](https://qwenlm.github.io/qwen-code-docs/en/users/features/approval-mode/)
cannot establish that your exact formatter or QA command will work.
On refusal, stop and [review the affected action](diagnostics.md#permission-reports)
with the operator. Preserve denials and sandbox boundaries. Avoid broad
grants, alternate tools or a different checkout to get past a refusal.

## Keep instructions focused

In Qwen Code 0.32.0 the default context filenames include `QWEN.md` and `AGENTS.md`.
Custom [context settings](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/settings/)
such as `context.fileName` can change discovery.

- Keep shared conventions in the team's existing guide, such as
  `AGENTS.md`. Add project `QWEN.md` only for distinct guidance.
- A global `QWEN.md` (normally `~/.qwen/QWEN.md`) is optional. Adapt the
  [example](../examples/QWEN.md.example) selectively. For personal project guidance,
  check support for `.qwen/QWEN.local.md` and ensure it stays private.
- Keep the current scope and acceptance criteria in the brief. The supervisor
  maintains assignment continuity. Native
  [memory](https://qwenlm.github.io/qwen-code-docs/en/users/features/memory/),
  checkpoints and [hooks](https://qwenlm.github.io/qwen-code-docs/en/users/features/hooks/)
  can help recover context. Check for stale tasks, mandatory journals or
  conversational reports that conflict with the current assignment.
  Project hooks may require separate approval.

## Check the launcher and workspace

Ask before inspecting personal instructions or wrappers. Use narrowly
scoped, nonsecret evidence or redacted excerpts. Keep credentials,
environment files, memory stores and session histories private.

A shell alias may never reach the selected executable. Review authorized
wrapper behavior for changed arguments, injected instructions, redirected
stdin or extra stdout. A different `QWEN_HOME` can change native account
and settings discovery. Check temporary directory overrides separately.

Use authorized private scratch space. An existing `.qwen` directory grants
no permission to write artifacts. Handoff reserves `QWEN_WORK_DIR` for
private supervisor records. See [process environments](configuration.md#client-environment)
and [conflicting instructions](diagnostics.md#conflicting-native-instructions).

## Read relevant ranges

In Qwen Code 0.32.0, `read_file` can mark a response truncated for a
nonzero offset or a selection ending before EOF, as well as for actual
output limits. Check the returned range and continue from the missing
lines only when needed. The flag alone cannot establish lost context or
a need to repeat the read. Handoff does not collect file contents from
tool results for this measurement. Its completion summary limit is separate.

## Verify one small change

Put recurring developer checks in [verification](configuration.md#validation-compatibility)
or give the approved plan in the assignment. Avoid unconditional test
commands in general guidance. Qwen runs full QA after final edits on each
development part and attempt. It waits for the last tool result and sends
`structured_output` alone. The client can skip actions combined with that
report. The supervisor independently reviews the changes and evidence.

Choose a [disposable trial](prompts.md#disposable-compatibility-trial) or
[onboard your project](prompts.md#assess-an-existing-project).
Limit conclusions to the configuration and capabilities actually exercised.
After a material change, reassess what it affects. For example, a new
model may need a tool and completion check, while a new checkout needs
its own access review.
