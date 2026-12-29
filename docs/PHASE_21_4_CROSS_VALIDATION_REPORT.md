# Phase 21.4 — Leave-One-Repo-Out Cross-Validation Report

5-fold `GroupKFold` grouped strictly by source repository (`trainval`: 5 repos, `7,866` obs, `437` files).

| Regressor Family | Ratio `>= 10 KB` MAE | Ratio `>= 10 KB` R² | Comp Speed R² | Memory `log1p` R² |
| :--- | ---: | ---: | ---: | ---: |
| **`gradient_boosting`** *(selected)* | **0.0572** | **+0.3146** | **+0.5534** | **+0.3816** |
| `extra_trees` | 0.0738 | +0.0454 | +0.4501 | -2.1199 |
| `random_forest` | 0.0879 | -0.1701 | +0.5718 | -0.1789 |
| `hist_gradient_boosting` | 0.0929 | -0.6299 | +0.4891 | -1.6109 |

Full per-extension breakdown and train-mean baseline stored in `models/phase21_4/phase21_4_evaluation.json`.
