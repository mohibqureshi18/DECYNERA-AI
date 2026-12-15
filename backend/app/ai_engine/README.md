# AI Engine (Layer 3)

- `modules/` – the six intelligence modules (Business Intelligence, Customer Intelligence,
  Next Best Action, Campaign Optimization, Content Strategy, Business Planning).
- `evidence/` – Rule-Based Evidence layer (checks rules, validates supporting data).
- `decision_engine/` – combines module outputs, ranks actions, selects the Next Best Action.

Heavy ML training code lives in `/ml`, RAG code in `/rag`; this package calls into them.
