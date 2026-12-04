import numpy as np
import pandas as pd
from utils import load_data


def preprocess_data(df, target="price"):
    y = df[target].astype(float).reset_index(drop=True)
    X = df.drop(columns=[target]).reset_index(drop=True)

    num_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = [c for c in X.columns if c not in num_cols]

    corr = X[num_cols].corr().abs()
    to_drop = set()
    for i in range(len(num_cols)):
        for j in range(i + 1, len(num_cols)):
            if corr.iloc[i, j] > 0.9:
                to_drop.add(num_cols[j])

    X = X.drop(columns=list(to_drop))
    num_cols = [c for c in num_cols if c not in to_drop]

    for col in num_cols:
        s = X[col]
        best_corr = abs(s.corr(y))
        candidates = {}
        if (s > 0).all():
            candidates["log"] = np.log(s)
        elif (s >= 0).all():
            candidates["log1p"] = np.log1p(s)
        if (s >= 0).all():
            candidates["sqrt"] = np.sqrt(s)

        for transformed in candidates.values():
            new_corr = abs(transformed.corr(y))
            if new_corr > best_corr:
                best_corr = new_corr
                X[col] = transformed

    X = pd.get_dummies(X, columns=cat_cols, drop_first=True, dtype=float)
    cat_dummy_cols = [c for c in X.columns if c not in num_cols]
    return X, y, num_cols, cat_dummy_cols


if __name__ == "__main__":
    X, y, num_cols, cat_cols = load_data()
    print("Shape:", X.shape)
    print("Numeric:", num_cols)
    print("Categorical:", cat_cols)
