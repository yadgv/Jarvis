---
type: reference
tags: [reference, keys, brain, council]
summary: "Where to get each free AI key and where to put it (PC .env, hub keys.env); more keys = bigger council"
updated: 2026-12-09
---
# Free AI keys

Every key is optional and free. Each one adds a backup brain and a seat on the [[council]] (up to 5 seats; set `COUNCIL_MEMBERS`).

**Where to put them:** on the PC, add `NAME=value` lines to `.env` in the Jarvis folder, then restart Hikari. The hub gets them from the PC on pairing, right after each hub update/restart, and every 6 h (never the Claude key). To add one straight on the hub, put it in `~/.jarvis-hub/keys.env` and run `sudo systemctl restart jarvis-hub`.

| Key | Where to get it | Free limit (Dec 2026) | Council model |
|---|---|---|---|
| `GROQ_API_KEY` | console.groq.com > API Keys (`gsk_...`) | ~1,000 req/day per model | gpt-oss-120b |
| `CEREBRAS_API_KEY` | cloud.cerebras.ai > API Keys (`csk-...`) | ~1M tokens/day | Qwen 3 235B |
| `GEMINI_API_KEY` | aistudio.google.com/apikey (`AIza...`) | ~250/day Flash | Gemini Flash |
| `MISTRAL_API_KEY` | console.mistral.ai > pick the free "Experiment" plan > API Keys | ~1B tokens/month | Mistral Medium |
| `GITHUB_MODELS_TOKEN` | github.com/settings/personal-access-tokens > fine-grained, Models: Read-only | 50-150/day | GPT-4.1 mini |
| `NVIDIA_API_KEY` | build.nvidia.com > sign in > Get API Key (`nvapi-...`) | free credits, ~40 req/min | Nemotron 3 Ultra / Llama 3.3 70B |
| `ZAI_API_KEY` | z.ai > sign in > API Keys | GLM Flash models free | GLM-4.7 Flash |
| `SAMBANOVA_API_KEY` | cloud.sambanova.ai > API Keys | free tier, rate-limited, very fast | gpt-oss-120b |
| `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` | dash.cloudflare.com > AI > Workers AI > Use REST API (token + account ID) | 10,000 neurons/day | gpt-oss-120b |
| `COHERE_API_KEY` | dashboard.cohere.com > API Keys (trial) | ~1,000 calls/month, shared with Arabic speech | Command A |
| `OPENROUTER_API_KEY` | openrouter.ai/keys (`sk-or-...`) | 50/day on `:free` models | Llama 3.3 70B free |

A provider whose model is retired or busy is skipped for that council (the next model in its list is tried). Claude is never a seat; it chairs only when he says "with Claude".
