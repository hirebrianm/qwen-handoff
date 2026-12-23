# Choose a Qwen Code backend

Qwen Code is the tool-using client on your machine. The model runs wherever
its configured provider runs. Install a trusted release and check
`qwen --version` and `qwen --help`. Disposable compatibility work uses
0.30.6. Verify newer versions separately. For example, with a supported
Node.js and npm installation using a user-owned prefix, follow the
[client deployment guide](https://qwenlm.github.io/qwen-code-docs/en/developers/development/deployment/)
and pin the client for your first trial.

```sh
npm install -g @qwen-code/qwen-code@0.30.6
command -v qwen
qwen --version
```

The supervisor itself requires no Node runtime. Use the trusted absolute
launcher path from this installation. Keep Node and other required programs
on a trusted absolute PATH outside the checkout.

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
Use the exact served model identifier throughout. Do not expose an
unauthenticated listener to other machines. The following illustrates
a private routing file for a server ignoring the dummy API key.
Use a separate file for each provider. Routing selects a temporary home.
Review the [settings import](configuration.md#client-isolation) first.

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

The local integration was exercised with a preconfigured compatible route.
The illustrated server, template and model combination needs your own
trial. A models listing alone does not establish tool compatibility.

## Hosted endpoint

For Alibaba Cloud Model Studio, consult the official
[OpenAI compatibility guide](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope)
and [endpoint list](https://www.alibabacloud.com/help/en/model-studio/base-url).
Use the HTTPS compatible-mode base for your workspace and region, including
the documented version suffix. Obtain an authorized model ID and matching
regional key. Check streaming and tools for that model. In a separate
private routing file adapt the JSON above.

1. Replace **both** URLs with the verified provider base URL. Check the
   domain before entering a key. Replace both model identifiers and the
   display name. Select that same ID in your trusted profile.
2. Replace the dummy value of `env.OPENAI_API_KEY` using a private editor.
   Use a scoped revocable credential. Never send a real key to the sample
   local endpoint, put it on the command line or commit it.
3. Confirm pricing, data-use and residency terms and permission to send
   source, prompts, validation output and other tool results externally.
   Input, generated output and retries can all affect charges. Use
   provider-side controls. Only then try an investigation in a disposable project.

This is a documented provider option. No hosted inference was tested.
See Qwen Code [authentication](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/)
and [model providers](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/model-providers/).
Check model context limits at both ends and allow room for tool results and
generation. Do not claim an output cap based on the context window.

## Check the effective route

If Qwen Code already works in the intended checkout, start with your normal
client configuration. Check the effective provider and model before sending
source. Ambient settings and project hooks can change client behavior.

For a separate temporary client home, save the reviewed routing object as
`~/.config/qwen-handoff/routing.json` at mode 0600. Set `client_settings`
to the absolute path. See [client isolation](configuration.md#client-isolation).
An exported key alone is insufficient in this mode. Verify the actual
route using harmless input. Doctor cannot verify a live endpoint.

Follow the [tutorial](tutorial.md) to exercise a full native edit and QA cycle.
