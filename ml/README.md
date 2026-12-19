# ML (Member 2)

| Folder | Purpose |
|---|---|
| `data/raw/` | Put the Kaggle *Pakistan's Largest E-Commerce Dataset* CSV here (git-ignored). |
| `data/processed/` | Cleaned outputs (git-ignored). |
| `preprocessing/` | Load, validate, standardize the raw CSV. |
| `feature_extraction/` | Revenue, order frequency, recency, monetary, trends. |
| `rfm/` | RFM scoring and segmentation. |
| `churn/` | Churn target definition, model training and evaluation (precision, recall, F1). |
| `recommendations/` | Next Best Action rules and ranking inputs. |
| `notebooks/` | Exploration. |

Week 1 task: run `python -m preprocessing.inspect_dataset data/raw/<file>.csv` from this folder
to print the real column names, types and missing values before writing any cleaning code.

## Where the production pipeline lives

The cleaning, validation, standardization and feature code that runs on every upload is in
`backend/app/pipeline/` (so the API container can use it). Use it from notebooks:

```python
import sys; sys.path.insert(0, "../backend")
from app.pipeline.standardize import standardize
from app.pipeline.validate import validate
from app.pipeline.features import customer_features
from app.intelligence.customers import score_rfm       # RFM segments
from app.intelligence import churn                       # churn.train(records)
```

When the real Kaggle file is inspected, add any new column names to `ALIASES` in
`standardize.py` and any new status spellings to `STATUS_CANONICAL`.
