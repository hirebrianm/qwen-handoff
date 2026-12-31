# Connect a model to Qwen Code

**What do I enter when Qwen Handoff asks for my model ID?** Give it
the exact identifier your provider accepts for the model selected in
Qwen Code. For example, if your entry says `"id": "gpt-5.4-mini"` and
`"name": "My coding model"`, enter **`gpt-5.4-mini`**. Keep the spelling,
punctuation and any namespace. Never enter a key, display label or URL.

Installing Qwen Code gives you a development client. The **model**
generates its answers. The **provider** runs that model. You can choose
a non-Qwen model independently of the [coding assistant](supervisors.md)
that supervises the work. [Ask for help finding your ID](prompts.md#find-my-model-id).

## Connect in chat

Already connected? [Confirm your selection](#check-the-effective-route).
Otherwise paste this into your coding assistant, even if Handoff is missing.

```text
Help me connect Qwen Code to a model for Qwen Handoff.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/providers.md

Ask if I have hosted API access, a local server or neither.
Explain costs and privacy. Guide me through private sign-in
if needed and show me how to select a model in Qwen Code.
Help me confirm the destination and exact model ID.

Never read keys or ask for settings files.
Ask before local access, provider contact or changes.
Stop before sending a model request.
```

Use your own private terminal or provider sign-in page for credentials.
Return to chat with only the approved, nonsecret model ID.

**Keep one value handy.** If the picker says `LM Studio coding` and
the server returns `"id": "local-code"`, give Handoff `local-code`.
[No models listed?](diagnostics.md#model-and-login-problems)
Once you [confirm the route](#check-the-effective-route),
[install and check Handoff](getting-started.md#5-install-and-check-handoff).

## Choose one route

- **Already connected?** In Qwen Code check `/model` and
  [confirm the route](#check-the-effective-route). Keep working settings.
- **No model yet?** Get API access through [OpenAI](#hosted-endpoint),
  [QwenCloud](#qwencloud) or [Anthropic](#anthropic). No dedicated GPU
  is needed. Check billing separately from any chat subscription.
- **Prefer local inference?** [LM Studio](#lm-studio) and
  [llama.cpp](#llamacpp) can run downloaded models on suitable hardware
  without a paid inference account. Check licensing and available memory.
- **Already have a server?** Use the [private endpoint](#private-endpoint)
  route for another computer or a company gateway.

## Before connecting

[Install Qwen Code](getting-started.md#3-install-the-applications) if needed.

A provider's application programming interface (API) accepts requests at
an **endpoint**. The **base URL** is the common address the client builds
on. For example, the OpenAI client appends `/chat/completions` to a base
ending in `/v1`. An **API key** is a secret that authorizes use of an account.

Approve the destination, pricing and data handling.
Hosted models can receive instructions, source, tool results and diagnostic
output. A chat plan may exclude API use. Input, output, retries and corrections
can all cost money. Use provider-side spending controls. Local servers use
your machine's memory and compute. Neither route controls supervisor traffic,
hooks, telemetry or network access from project commands.

## Configure the client

**Terminal.** If Qwen Code is already open, stay in that session. Otherwise
start `qwen` once in an empty, trusted directory.

**Inside Qwen Code.** For interactive setup use
[`/auth`](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/)
for the supported account or provider, then
[`/model`](https://qwenlm.github.io/qwen-code-docs/en/users/features/commands/)
to select the model. Options vary by version. A custom provider may contact
the server to list models during setup. Check the destination and how
credentials will be stored before proceeding. If the menu shows only a
friendly label, match it to the ID in the provider catalog or native entry.

**Manual alternative for Qwen Code 0.32.0.** Close the client first.
Use one provider settings example in `~/.qwen/settings.json`. Use a
private editor. Keep the directory accessible only to you (0700) and the
file at 0600. Check your version's schema before applying examples.

- **Existing file or login?** Back it up privately. Keep working settings.
  To add a model, merge just its entry into the matching provider array.
  Preserve other entries, version, auth choice, permissions and hooks.
  Select deliberately with `/model`. Review the version's
  [settings](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/settings/)
  before migrating older files.
- **Real keys** belong in an approved secret manager or protected launch
  environment. Supply the named variable to the process starting Qwen Code,
  including launches from your supervisor. Its tools may inherit the key.
  Keep it out of chat, shell history, JSON, Git and Handoff profiles.
  Never reuse a hosted key for a local service.

### Supply a key privately

For a one-session example, open a **private Bash terminal** with tracing
off. After verifying the destination, run the following line and type the
key only at the hidden prompt. Substitute the appropriate variable name
in both places for another provider. Skip this for a local server
that requires no key.

```bash
read -r -s -p 'OpenAI API key: ' OPENAI_API_KEY && export OPENAI_API_KEY
```

A desktop app started separately may lack the export. For supervised
work use an approved credential source available to the worker.
Only launch a supervisor from that shell if it and
its child processes may access the key. Close the shell when finished.

## Hosted endpoint

### OpenAI

[Check setup and costs](#before-connecting) first. For manual setup use
`~/.qwen/settings.json`. Merge into existing settings and supply the key
[privately](#supply-a-key-privately).

For OpenAI, obtain project API access and supply a scoped
[API key](https://platform.openai.com/docs/api-reference/authentication)
as `OPENAI_API_KEY`. Check [available IDs](https://developers.openai.com/api/reference/resources/models/methods/list)
and [model capabilities](https://developers.openai.com/api/docs/models/gpt-5.4-mini).
If available, give Handoff **`gpt-5.4-mini`**. Otherwise replace both ID
values below with one your account supports.

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "openai"}},
  "model": {"name": "gpt-5.4-mini", "baseUrl": "https://api.openai.com/v1"},
  "modelProviders": {
    "openai": [{
      "id": "gpt-5.4-mini",
      "name": "My coding model",
      "envKey": "OPENAI_API_KEY",
      "baseUrl": "https://api.openai.com/v1",
      "wireApi": "chat-completions"
    }]
  }
}
```

| Field | Meaning in this example |
| --- | --- |
| `security.auth.selectedType` | Selects the `openai` provider group |
| `modelProviders.openai[].id` | **Copy this value to Handoff** |
| Entry `name` | Friendly label in the picker |
| `model.name` | Selected model ID, matching `id` |
| Both `baseUrl` values | Same approved destination |
| `envKey` | Name of the credential variable |
| `wireApi` | Chat Completions protocol |

Next, [confirm this selection](#check-the-effective-route).

### QwenCloud

[Check setup and costs](#before-connecting) first. For manual setup use
`~/.qwen/settings.json`. Merge into existing settings and supply the key
[privately](#supply-a-key-privately).

For a QwenCloud **international standard API key**, use the
[Qwen Code authentication guide](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/)
to confirm the service, key type and available models. Supply `QWENCLOUD_API_KEY`.
Give Handoff **`qwen3.8-max`** if enabled, or replace both IDs and use
that selection. A token plan or a regional Alibaba Cloud Model Studio
workspace can require a different key and address. For the latter, use
the [workspace-specific compatible base](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope)
in both places with the matching key variable and model.

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "openai"}},
  "model": {
    "name": "qwen3.8-max",
    "baseUrl": "https://maas.qwencloudapi.com/compatible-mode/v1"
  },
  "modelProviders": {
    "openai": [{
      "id": "qwen3.8-max", "name": "QwenCloud coding",
      "envKey": "QWENCLOUD_API_KEY",
      "baseUrl": "https://maas.qwencloudapi.com/compatible-mode/v1",
      "wireApi": "chat-completions"
    }]
  }
}
```

Next, [confirm this selection](#check-the-effective-route).

### Anthropic

[Check setup and costs](#before-connecting) first. For manual setup use
`~/.qwen/settings.json`. Merge into existing settings and supply the key
[privately](#supply-a-key-privately).

With a [Claude API account](https://platform.claude.com/docs/en/api/overview)
and developer key in `ANTHROPIC_API_KEY`, select the native Anthropic
Messages protocol. Use the service root without `/v1/messages`. Check the
[Claude API ID](https://platform.claude.com/docs/en/models/overview) against
your account. Give Handoff **`claude-sonnet-5-6`** or replace both IDs
with your enabled selection. Qwen Code remains the worker. This model choice does
not verify Claude Code as a supervisor.

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "anthropic"}},
  "model": {"name": "claude-sonnet-5-6", "baseUrl": "https://api.anthropic.com"},
  "modelProviders": {
    "anthropic": [{
      "id": "claude-sonnet-5-6", "name": "Hosted Sonnet",
      "envKey": "ANTHROPIC_API_KEY",
      "baseUrl": "https://api.anthropic.com"
    }]
  }
}
```

Next, [confirm this selection](#check-the-effective-route).

## Local endpoint

`localhost` or `127.0.0.1` means the computer running Qwen Code. The
number after the colon is the port where the server listens. Keep
unauthenticated examples on loopback. Other local processes may still
reach them. For a different computer use a [private endpoint](#private-endpoint).

### LM Studio

[Review setup](#before-connecting) first. On the computer running Qwen Code,
[install LM Studio](https://lmstudio.ai/download), download and
load a [tool-capable model](https://lmstudio.ai/docs/developer/openai-compat/tools)
that fits your memory. In the [Developer tab](https://lmstudio.ai/docs/developer/core/server)
start the server on loopback and confirm the port.

**Terminal.** On the Qwen Code computer, list models. Use this
command only for a local service without authentication.
If authentication is enabled, keep it and use the
[authorized procedure](https://lmstudio.ai/docs/developer/core/authentication).

```sh
curl -fsS http://127.0.0.1:1234/v1/models
```

**Illustrative [model list](https://lmstudio.ai/docs/developer/openai-compat/models).**
Your actual identifier will depend on the model you serve.

```json
{
  "data": [{
    "id": "local-code",
    "object": "model"
  }]
}
```

| Where | Example value |
| --- | --- |
| Server `id` | `local-code` |
| Provider entry `id` | `local-code` |
| Selected `model.name` | `local-code` |
| Picker `name` | LM Studio coding |
| **Give Handoff** | **`local-code`** |

**File — `~/.qwen/settings.json`.** Replace both `local-code` values
with the desired returned ID. Match both ports to your server. Merge
carefully if configured. The dummy value is for an unauthenticated
loopback server only. Ensure no secret is inherited. For authenticated
use, omit `env` and supply `LOCAL_MODEL_KEY` [privately](#supply-a-key-privately).

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "openai"}},
  "model": {"name": "local-code", "baseUrl": "http://127.0.0.1:1234/v1"},
  "modelProviders": {
    "openai": [{
      "id": "local-code", "name": "LM Studio coding",
      "envKey": "LOCAL_MODEL_KEY", "baseUrl": "http://127.0.0.1:1234/v1",
      "wireApi": "chat-completions"
    }]
  },
  "env": {"LOCAL_MODEL_KEY": "unused-local-placeholder"},
  "privacy": {"usageStatisticsEnabled": false}
}
```

Give Handoff the returned ID. [Verify the connection](#check-the-effective-route).
If the list is empty, check the loaded model and server address first.

### llama.cpp

[Review setup](#before-connecting) first. For the same computer, install
[llama.cpp](https://github.com/ggml-org/llama.cpp), obtain a compatible
GGUF model file and check its [tool template](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md).
Confirm these options in your [server build](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).
For a server on **another computer**, go to [private endpoint](#private-endpoint).

**Server terminal.** Replace the model path. Keep the listener on loopback.

```sh
MODEL_FILE="/absolute/path/to/model.gguf"
llama-server -m "$MODEL_FILE" --alias local-code --jinja --host 127.0.0.1 --port 8080
```

**Second terminal.** Check the alias on this local service. If it
requires authentication, use the server’s authorized listing procedure.

```sh
curl -fsS http://127.0.0.1:8080/v1/models
```

Expect an `id` of **`local-code`**. Use that for Handoff. If you change
the alias or port, update both occurrences in the settings.

**File — `~/.qwen/settings.json`.** Merge with existing settings.
Only use the placeholder on loopback with no inherited secret. For
an authenticated server omit `env` and supply `LOCAL_MODEL_KEY`
[privately](#supply-a-key-privately). Preserve server protections.

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "openai"}},
  "model": {"name": "local-code", "baseUrl": "http://127.0.0.1:8080/v1"},
  "modelProviders": {
    "openai": [{
      "id": "local-code", "name": "Local code",
      "envKey": "LOCAL_MODEL_KEY", "baseUrl": "http://127.0.0.1:8080/v1",
      "wireApi": "chat-completions"
    }]
  },
  "env": {"LOCAL_MODEL_KEY": "unused-local-placeholder"},
  "privacy": {"usageStatisticsEnabled": false}
}
```

[Confirm the route](#check-the-effective-route). Keep the server running
until the trial finishes, then stop it when no longer needed.

### Private endpoint

For a server on another computer, `127.0.0.1` on your workstation points
back to that workstation. Obtain an approved authenticated HTTPS address
or an existing secure tunnel from the operator. Keep firewalls and access
controls in place. Never expose a bare inference listener to the network.

1. [Check setup and data policy](#before-connecting). Ask for the protocol,
   base URL, credential variable and exact deployment ID. Stop if uncertain.
2. For OpenAI-compatible Chat Completions, adapt the [OpenAI settings](#openai)
   in `~/.qwen/settings.json`. Merge into existing files. Replace **both**
   URLs and **both** IDs, set a distinct label and use the gateway's
   `envKey`. Supply that credential [privately](#supply-a-key-privately).
3. After restarting Qwen Code check `/model` against the authorized service listing.
   Give Handoff the exact deployment ID. [Verify the destination](#check-the-effective-route)
   from the computer and environment that will run Qwen Code.

## Check the effective route

If you use a custom `QWEN_HOME`, check the `settings.json` in that
directory. Use an absolute path. A different home can change accounts,
trust and hooks. Keep the intended [client environment](configuration.md#client-environment)
consistent across launches.

1. **Confirm selection.** If you edited settings and the client is closed, start it
   from the intended environment. In Qwen Code check `/model` and verify the
   account, provider, protocol and URL privately. Duplicate IDs can point
   to different services. See
   [native provider selection](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/).
   Handoff passes `--model`. A [profile](cli.md#selection-rules) can supply
   that ID but cannot configure the connection.
2. **Optional live check.** In the same chat ask “Guide me through one
   Qwen Code connection test. Wait for my approval of the destination, data and
   cost.” If approved, in an empty trusted directory ask Qwen Code to
   `Reply with OK without using tools.` Expect a reply. Verify the actual
   destination and model with approved provider or server evidence.
   Resolve [environment differences](diagnostics.md#model-and-login-problems)
   before sharing project code. Stop if the route is uncertain.
3. **Prove delegation separately.** Streaming delivers partial responses.
   Native tool calls let the model request real actions from the client.
   Structured completion requires a separate final tool call reporting
   status and summary after the last action. Parsing settings, listing a
   model and chatting leave these abilities unproven. Return to
   [install and check Handoff](getting-started.md#5-install-and-check-handoff),
   then authorize the [disposable trial](prompts.md#disposable-compatibility-trial).

**Evidence.** In disposable Qwen Code 0.32.0 tests, the OpenAI, QwenCloud,
Anthropic and port 8080 examples sent the expected model, synthetic credential and streaming request to
a scripted loopback server. Tests replaced the server address, kept the
API path, disabled updates and usage statistics, and confirmed a separate
structured result. They exercised no real models, hosted accounts, LM Studio
or llama.cpp. The LM Studio port 1234 variant is illustrative.
The [operational session](../README.md#one-overnight-session)
used a local model. Test your own combination before relying on it.
