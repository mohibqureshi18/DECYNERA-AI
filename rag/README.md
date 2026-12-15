# RAG (Content Strategy and knowledge-base answers)

| Folder | Purpose |
|---|---|
| `document_processing/` | Load PDFs, FAQs and web pages; split into chunks. |
| `embeddings/` | Embedding model wrapper (OpenAI embeddings by default). |
| `vector_store/` | ChromaDB collections, one per tenant so knowledge stays isolated. |

Scheduled for Weeks 13–14 at prototype level. LLMs are not retrained; knowledge is
improved by updating documents and re-embedding them.
