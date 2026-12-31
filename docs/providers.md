# Choose a Qwen Code backend

**What do I enter when Qwen Handoff asks for my model ID?** Give it
the exact identifier your provider accepts for the model selected in
Qwen Code. For example, if your entry says `"id": "gpt-5.4-mini"` and
`"name": "My coding model"`, enter **`gpt-5.4-mini`**. Keep the spelling,
punctuation and any namespace. Never enter a key, display label or URL.

Qwen Code is the client. You still need a provider to run a model.
The model needn't be a Qwen model. Already connected?
[Check your route](#check-the-effective-route) and keep your settings.

## Choose one route

- **Have an API account?** Use [OpenAI](#hosted-endpoint),
  [QwenCloud](#qwencloud) or [Anthropic](#anthropic), subject to account access.
- **Have a local model?** Use [LM Studio or llama.cpp](#local-endpoint).
- **Have a company gateway?** For OpenAI-compatible Chat Completions,
  adapt the OpenAI example using the gateway's approved base URL, key
  variable and exact deployment ID. Confirm protocol and data policy first.

A provider's application programming interface (API) accepts requests at
an **endpoint**. The **base URL** is the common address the client builds
on. For example, the OpenAI client appends `/chat/completions` to a base
ending in `/v1`. An **API key** is a secret that authorizes use of an account.

**Before connecting**, approve the destination, pricing and data handling.
Hosted models can receive instructions, source, tool results and diagnostic
output. A chat plan may exclude API use. Input, output, retries and corrections
can all cost money. Use provider-side spending controls. Local servers use
your machine's memory and compute. Neither route controls supervisor traffic,
hooks, telemetry or network access from project commands.

## Configure the client

In a terminal outside projects, start `qwen`. In Qwen Code, use
[`/auth`](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/)
for the supported account or provider, then
[`/model`](https://qwenlm.github.io/qwen-code-docs/en/users/features/commands/)
to select the model. Options vary by version. A custom provider may contact
the server to list models during setup. Check the destination and how
credentials will be stored before proceeding. If the menu shows only a
friendly label, match it to the ID in the provider catalog or native entry.

**Manual alternative for Qwen Code 0.32.0.** Each JSON block below is
a complete example for a fresh private `~/.qwen/settings.json`. Use a
private editor. Keep the directory accessible only to you (0700) and the
file at 0600. Restart Qwen Code after editing.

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

For a one-session example, open a **private Bash terminal** with tracing
off. After verifying the destination, run the following line and type the
key only at the hidden prompt. Substitute the appropriate variable name
in both places for another provider. Skip this for a local server
that requires no key.

```bash
read -r -s -p 'OpenAI API key: ' OPENAI_API_KEY && export OPENAI_API_KEY
```

Start `qwen` from that shell after configuring the provider. A desktop app
started separately may lack the export. For supervised work use an approved credential source available
to the worker. Only launch a supervisor from that shell if it and
its child processes may access the key. Close the shell when finished.

## Hosted endpoint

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

### QwenCloud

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

### Anthropic

With a [Claude API account](https://platform.claude.com/docs/en/api/overview)
and developer key in `ANTHROPIC_API_KEY`, select the native Anthropic
Messages protocol. Use the service root without `/v1/messages`. Check the
[Claude API ID](https://platform.claude.com/docs/en/models/overview) against
your account. Give Handoff **`claude-sonnet-5-6`** or replace both IDs
with your enabled selection. Qwen Code remains the worker.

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

## Local endpoint

Choose one server. Keep it on loopback (`127.0.0.1`), accessible from the
client machine. Other local processes may still reach it. Check model
licensing, memory requirements and tool support before loading weights.

**[LM Studio](https://lmstudio.ai/download)** — download and load a
[tool-capable model](https://lmstudio.ai/docs/developer/openai-compat/tools).
In the [Developer tab](https://lmstudio.ai/docs/developer/core/server),
start the server and confirm the displayed address. If using the default
port without authentication, run this in a terminal.

```sh
curl -fsS http://127.0.0.1:1234/v1/models
```

Copy the desired [result's `id`](https://lmstudio.ai/docs/developer/openai-compat/models).
Use it for **both** `local-code` values below and for Handoff. Change both
ports to `1234` or your actual port. If authentication is enabled, use the
[authorized listing procedure](https://lmstudio.ai/docs/developer/core/authentication)
and supply the token privately as `LOCAL_MODEL_KEY`. For that authenticated
setup, omit the `env` block.

**[llama.cpp](https://github.com/ggml-org/llama.cpp)** — with
[llama-server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
installed, choose a reviewed GGUF model file and compatible tool chat
[template](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md).
Set `MODEL_FILE` to the absolute path of the GGUF file. Check your build's options.
In one terminal run the server, then in another check the alias.

```sh
llama-server -m "$MODEL_FILE" --alias local-code --jinja --host 127.0.0.1 --port 8080
```

```sh
curl -fsS http://127.0.0.1:8080/v1/models
```

Expect **`local-code`**. Give that alias to Handoff. Stop the server
when finished. The placeholder below is for a local service ignoring
the key. Ensure the variable has no inherited secret.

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

## Check the effective route

If you use a custom `QWEN_HOME`, check the `settings.json` in that
directory. Use an absolute path. A different home can change accounts,
trust and hooks. Keep the intended [client environment](configuration.md#client-environment)
consistent across launches.

1. **Confirm selection.** Reopen `qwen`, check `/model` and verify the
   account, provider, protocol and URL privately. Duplicate IDs can point
   to different services. See
   [native provider selection](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/).
   Handoff passes `--model`. A [profile](cli.md#selection-rules) can supply
   that ID but cannot configure the connection.
2. **Optional live check.** Only with permission for inference and data
   transfer, in an empty trusted directory ask Qwen Code to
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

**Evidence.** In disposable Qwen Code 0.32.0 tests, all four JSON examples
sent the expected model, synthetic credential and streaming request to
a scripted loopback server. Tests replaced the server address, kept the
API path, disabled updates and usage statistics, and confirmed a separate
structured result. They exercised no real models, hosted accounts, LM Studio
or llama.cpp. The [operational session](../README.md#one-overnight-session)
used a local model. Test your own combination before relying on it.
