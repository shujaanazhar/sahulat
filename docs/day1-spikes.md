# Day 1 Spikes

> Antigravity runs these on Day 1 and reports findings here. All other work depends on outcomes.

## Spike 1: Hackathon credit verification

- [ ] Human redeems `goo.gle/aiseekho2026-hackcredits1`
- [ ] Confirm credit dashboard total: $___ (currently $5 base)
- [ ] Decide: if <$50, ALL agents stay on 2.5 Flash/Lite; reserve 3.1 Pro for Manager only at COST_CAP_USD=4.

## Spike 2: Gemini Urdu audio quality

- [ ] Generate 5 voice samples (Urdu / Roman Urdu / English) of typical service requests
- [ ] Send each through Gemini 2.5 Flash multimodal
- [ ] Send each through Gemini 3 Pro Preview multimodal
- [ ] Score transcription quality + intent extraction quality
- [ ] Pick winner for Intake Agent
- [ ] Document cost per call

| Sample | Language | 2.5 Flash transcription | 3 Pro transcription | Winner |
|---|---|---|---|---|
| 1 | Urdu | | | |
| 2 | Roman Urdu | | | |
| 3 | English | | | |
| 4 | Mixed | | | |
| 5 | Voice with noise | | | |

## Spike 3: Antigravity multi-developer support

- [ ] Both team members open `Services/sahulat/` in Antigravity
- [ ] Confirm both can spawn agents simultaneously without conflict

## Spike 4: Cloud Run hello-world deploy

- [ ] Deploy placeholder FastAPI to Cloud Run in `asia-south1`
- [ ] Confirm /health returns 200
- [ ] Document cold-start time and cost
