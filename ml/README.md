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
