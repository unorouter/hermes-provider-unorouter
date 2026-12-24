# UnoRouter for Hermes Agent

Adds [UnoRouter](https://unorouter.com) as a model provider to [Hermes Agent](https://github.com/NousResearch/hermes-agent). One key, one prepaid balance, one OpenAI-compatible endpoint.

## Install

```bash
hermes plugins install unorouter/hermes-provider-unorouter#unorouter
hermes plugins enable unorouter
hermes model
```

Create the key at https://unorouter.com/en/token. Hermes asks for it once and stores it as `UNOROUTER_API_KEY`.

```bash
hermes --provider unorouter -m deepseek-v4.1-flash
```

## What it does

- The picker lists the models with tool calling and at least 64,000 tokens of context. You can type any other id.
- Hermes knows the real context window of each model, so it compacts a long session at the right time.
- `/reasoning` is sent as `reasoning_effort`, only to models that support it.

## What leaves your machine

- Your prompts and tool results go to `https://api.unorouter.com/v1`, or to `UNOROUTER_BASE_URL` if you set it, through Hermes' own client. UnoRouter passes them to third-party model providers. Each model page shows the provider's country and whether it stores or trains on data.
- The plugin fetches the public model list from `https://api.unorouter.com/api/pricing` once per process, without your key, sometimes on a short background thread.
- Requests carry the header `X-Title: Hermes Agent`, so UnoRouter can count how many requests come from Hermes.
- No telemetry, no file access, no commands, no self-updates, no Python dependencies.

UnoRouter runs this service and maintains this plugin. MIT license.
