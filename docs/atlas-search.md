# Atlas Search setup

Create an Atlas Search index on the `notes` collection named `recall_notes` with this definition, then set `ATLAS_SEARCH_ENABLED=true`:

```json
{
  "mappings": {
    "dynamic": false,
    "fields": {
      "workspace_id": { "type": "token" },
      "title": [{ "type": "string" }, { "type": "autocomplete", "tokenization": "edgeGram", "minGrams": 2, "maxGrams": 15 }],
      "plain_text_content": { "type": "string" },
      "tags": { "type": "string" },
      "status": { "type": "token" },
      "collection_id": { "type": "token" },
      "owner_id": { "type": "token" }
    }
  }
}
```

The search route filters by workspace in the Atlas Search compound and applies status/collection/role constraints after scoring. Title terms receive a higher boost than body and tag matches. Pagination is bounded. With Atlas Search disabled, the local-only fallback uses escaped regex matching and is not intended for production scale or relevance.
