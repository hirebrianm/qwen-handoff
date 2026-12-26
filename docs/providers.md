# Choose a Qwen Code backend

Qwen Code runs on your machine. The model runs wherever its configured
provider runs. Already set up? [Check the effective route](#check-the-effective-route)
and keep your working configuration. Otherwise start with
[Qwen Code setup and client requirements](qwen-code.md). These examples
illustrate individual configurations. Use the approved selection for
each assignment.

## Local endpoint

Use an existing OpenAI-compatible service that supports streaming tool
calls. Alternatively, with a compatible GGUF model, chat template and
[llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md),
try this loopback-only example in a separate terminal. Set `MODEL_FILE`
to the reviewed local file first. Check your build's help and template
support. Close the server when finished.

```sh
llama-server -m "$MODEL_FILE" --alias local-code --jinja --host 127.0.0.1 --port 8080
```

Check `curl -fsS http://127.0.0.1:8080/v1/models` from the client machine.
For this example use the exact served model identifier. Do not expose an
unauthenticated listener to other machines. The following illustrates
a Qwen Code settings object for a server ignoring the dummy key.
Use a disposable native configuration first. Never overwrite an existing
login or copy a complete policy into another home without review.
See [native permissions](configuration.md#native-permissions-and-migration).

```json
{
  "$version": 4,
  "security": {"auth": {"selectedType": "openai"}},
  "model": {"name": "local-code", "baseUrl": "http://127.0.0.1:8080/v1"},
  "modelProviders": {
    "openai": [{
      "id": "local-code", "name": "Local code",
      "envKey": "OPENAI_API_KEY", "baseUrl": "http://127.0.0.1:8080/v1"
    }]
  },
  "env": {"OPENAI_API_KEY": "unused-local-placeholder"},
  "privacy": {"usageStatisticsEnabled": false}
}
```

Scripted loopback responses exercise the client and tool protocol.
The illustrated server, template and model combination needs your own
trial. A models listing alone does not establish tool compatibility.

## Hosted endpoint

For Alibaba Cloud Model Studio, consult the official
[OpenAI compatibility guide](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope)
and [endpoint list](https://www.alibabacloud.com/help/en/model-studio/base-url).
Use the HTTPS compatible-mode base for your workspace and region, including
the documented version suffix. Obtain an authorized model ID and matching
regional key. Check streaming and tools for that model. In a separate reviewed native configuration adapt the example.

1. Replace **both** URLs with the verified provider base URL. Check the
   domain before entering a key. Replace both model identifiers and the
   display name. Select that same ID in your trusted profile.
2. Remove the dummy `env` block. Supply `OPENAI_API_KEY` privately through
   the approved client environment. Use a scoped revocable credential. Never send a real key to the sample
   local endpoint, put it on the command line or commit it.
3. Confirm pricing, data-use and residency terms and permission to send
   source, prompts, validation output and other tool results externally.
   Input, generated output and retries can all affect charges. Use
   provider-side controls. Obtain explicit approval before any trial.

This is a documented provider option. No hosted inference was tested.
See Qwen Code [authentication](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/)
and [model providers](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/).

## Check the effective route

If Qwen Code already works in the intended checkout, start with your normal
client configuration. Check the effective provider and model before sending
source. Ambient settings and project hooks can change client behavior.

If you need a distinct setup, select it in Qwen Code itself. For example,
from a disposable account create a private directory outside the project,
set `QWEN_HOME` to its absolute path and use a private editor to place
the approved native `settings.json` there. Keep directories at 0700 and
settings at 0600. Set the same environment for the process launching
Handoff. Relative paths are evaluated from the launch root. Selecting a
different home can change trust, hooks and instructions. Check them first.
Do not pass a routing file to Handoff.

Confirm the actual account and destination privately using authorized
account information or an explicitly approved harmless request. Report only whether
they match. Stop if you cannot verify them. Doctor never contacts a provider.
Even local inference leaves other paths for data to leave the machine,
including Codex, hooks, client telemetry and project commands.

Follow the [tutorial](tutorial.md) to exercise a full native edit and QA cycle.
