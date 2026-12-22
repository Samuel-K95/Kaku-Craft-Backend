# Keku Craft docs

## Features & scenarios knowledge base

- **Human guide (≈60+ pages):** [`KEKU_CRAFT_FEATURES_AND_SCENARIOS.md`](./KEKU_CRAFT_FEATURES_AND_SCENARIOS.md)
- **Machine source of truth:** [`../cms/kb_entries.py`](../cms/kb_entries.py)
- **Regenerate the markdown:** `python docs/_generate_kb_doc.py` (from `Backend/`)

## Load into Ask Keku

```bash
python manage.py migrate
python manage.py seed_faqs          # optional product FAQs
python manage.py seed_rag_knowledge # upsert kb:* chunks
python manage.py seed_rag_knowledge --reindex  # full FAQ+product+CMS+KB text index
```

Ask Keku answers from published FAQ entries via keyword matching at `POST /api/cms/assistant/ask/`.
