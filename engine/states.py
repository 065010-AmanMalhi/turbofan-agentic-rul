"""
engine/states.py
----------------
Finds operating states (flight conditions for engines) with k-Means clustering.

Why: an engine at cruise and an engine at take-off read very different sensor values,
and both are normal. Each row is first given a state, and "normal" is then defined
separately for every state.

Function / class
- fit_states(ops, k) -> StateModel   learn k states from the operating settings
- StateModel.assign(ops) -> ndarray  state number (0..k-1) for each row
- StateModel.centres() -> DataFrame  centre of each state in original units

Same steps as the KNIME workflow: Normalizer (z-score) -> k-Means. State numbers are
re-ordered by the centre's settings so the numbering is the same on every run.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from config import RANDOM_SEED


@dataclass
class StateModel:
    scaler: StandardScaler
    kmeans: KMeans
    order: np.ndarray        # maps raw k-Means label -> stable state number
    columns: list

    def assign(self, ops: pd.DataFrame) -> np.ndarray:
        raw = self.kmeans.predict(self.scaler.transform(ops[self.columns]))
        return self.order[raw]

    def centres(self) -> pd.DataFrame:
        centres = self.scaler.inverse_transform(self.kmeans.cluster_centers_)
        table = pd.DataFrame(centres, columns=self.columns)
        table["state"] = self.order
        return table.sort_values("state").reset_index(drop=True)


def fit_states(ops: pd.DataFrame, k: int) -> StateModel:
    """Standardise the settings, cluster them into k states, number states by their centres."""
    columns = list(ops.columns)
    scaler = StandardScaler().fit(ops)
    kmeans = KMeans(n_clusters=k, n_init=10, random_state=RANDOM_SEED).fit(scaler.transform(ops))
    centres = scaler.inverse_transform(kmeans.cluster_centers_)
    # sort centres by setting 1, then 2, then 3 -> state 0 is the lowest-altitude condition
    rank = np.lexsort(tuple(np.round(centres[:, i], 3) for i in reversed(range(centres.shape[1]))))
    order = np.empty(k, dtype=int)
    order[rank] = np.arange(k)
    return StateModel(scaler, kmeans, order, columns)
