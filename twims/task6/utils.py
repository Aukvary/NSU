from pathlib import Path

import numpy as np
import pandas as pd


def preprocess_data(df, target_col="price"):
    y = df[target_col].astype(float).reset_index(drop=True)
    X = df.drop(columns=[target_col]).reset_index(drop=True)

    numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = [col for col in X.columns if col not in numeric_cols]

    if len(numeric_cols) > 1:
        corr_matrix = X[numeric_cols].corr().abs()
        upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))
        to_drop = [col for col in upper.columns if (upper[col] > 0.9).any()]
        X = X.drop(columns=to_drop)
        numeric_cols = [col for col in numeric_cols if col not in to_drop]

    X[numeric_cols] = X[numeric_cols].fillna(X[numeric_cols].median())
    if categorical_cols:
        for col in categorical_cols:
            X[col] = X[col].astype(object).fillna("Missing")
        X = pd.get_dummies(X, columns=categorical_cols, drop_first=True, dtype=float)
    dummy_cols = [col for col in X.columns if col not in numeric_cols]

    transformed_numeric_cols = []
    for col in numeric_cols:
        series = X[col].astype(float)
        if series.std() == 0 or y.std() == 0:
            transformed_numeric_cols.append(col)
            continue

        best_corr = abs(series.corr(y))
        best_series = series
        best_name = col

        candidates = {}
        if (series >= 0).all():
            candidates[f"log1p_{col}"] = np.log1p(series)
            candidates[f"sqrt_{col}"] = np.sqrt(series)
        if (series > 0).all():
            candidates[f"log_{col}"] = np.log(series)

        for cand_name, cand_series in candidates.items():
            if cand_series.std() > 0:
                cand_corr = abs(cand_series.corr(y))
                if cand_corr > best_corr + 1e-12:
                    best_corr = cand_corr
                    best_series = cand_series
                    best_name = cand_name

        if best_name != col:
            X = X.drop(columns=[col])
            X[best_name] = best_series
            transformed_numeric_cols.append(best_name)
        else:
            transformed_numeric_cols.append(col)

    ordered_cols = transformed_numeric_cols + dummy_cols
    X = X[ordered_cols].astype(float)
    return X, y, transformed_numeric_cols, dummy_cols


DATA_PATH = Path(__file__).resolve().parents[1] / "House_Price.csv"


def load_data(path=DATA_PATH):
    return preprocess_data(pd.read_csv(path))
