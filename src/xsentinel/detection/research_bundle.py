"""Versioned deployment adapter for the locked JSTIS five-method experiment.

No attack metadata is used by scoring. Only Full requests the clean Behavioral
model. Thresholds and reference ranks are exported, never fitted at request time.
"""
from pathlib import Path
import time
import lightgbm as lgb
import numpy as np
from sklearn.neighbors import NearestNeighbors
from xsentinel.schema import get_schema
from xsentinel.utils import read_json, sha256
from xsentinel.detection.detector import Detector
from xsentinel.detection.components import PRIMARY_PROTOCOL, COMPONENT_VERSIONS
from xsentinel.detection.calibration import rank

FORMAT = 'xsentinel-jstis-runtime-v1'
METHODS = ('M3_view_mass', 'X_primary_reduced', 'TADR', 'raw_knn_top32', 'X_primary_full')
RANKS = ('M3_view_mass', 'M4_shap_behavioral_conflict', 'M4_prob_gap')


class ResearchDetector(Detector):
    def components(self, x, **kwargs):
        x = self.schema.matrix(x)
        if len(x) != 1:
            return super().components(x, **kwargs)
        # NumPy advanced-index view reductions change their accumulation order
        # for a one-row array. The locked evaluation used batches with >=2 rows.
        # Duplicate only for arithmetic shape, then discard the duplicate; no
        # threshold rounding/tolerance is allowed to change strict alert flags.
        scores, details = super().components(np.repeat(x,2,axis=0), **kwargs)
        def first(value):
            if isinstance(value,np.ndarray): return value[:1]
            if isinstance(value,dict): return {k:first(v) for k,v in value.items()}
            return value
        return {k:v[:1] for k,v in scores.items()}, first(details)

    def scores(self, x):
        scores, details = self.components(x, include_strip=False)
        for method, component in (('X_primary_reduced', RANKS[1]), ('X_primary_full', RANKS[2])):
            scores[method] = (rank(self.rank_reference[RANKS[0]], scores[RANKS[0]]) +
                              rank(self.rank_reference[component], scores[component])) / 2
        scores['raw_knn_top32'] = self.raw_score(x)
        return {m: scores[m] for m in METHODS}, details

    def raw_score(self, x):
        transformed = np.sign(x.astype(np.float64)) * np.log1p(np.abs(x.astype(np.float64)))
        z = (transformed[:, self.raw_indices] - self.raw_mean) / self.raw_scale
        return self.raw_model.kneighbors(z)[0].mean(axis=1)

    def predict_selected(self, x, method):
        if method not in self.thresholds:
            raise ValueError('Unknown calibrated research method')
        start = time.perf_counter()
        component = {'X_primary_reduced': RANKS[1], 'X_primary_full': RANKS[2]}.get(method)
        needed = {RANKS[0], component} if component else {method}
        scores, details = self.components(x, include_strip=False,
            view_names={'behavioral'} if component == RANKS[2] else set(), needed_methods=needed)
        if component:
            value = (rank(self.rank_reference[RANKS[0]], scores[RANKS[0]]) +
                     rank(self.rank_reference[component], scores[component])) / 2
        elif method == 'raw_knn_top32':
            value = self.raw_score(self.schema.matrix(x))
        else:
            value = scores[method]
        return {method: value}, {method: value > self.thresholds[method]}, details, (time.perf_counter()-start)*1000

    @classmethod
    def load(cls, directory, expected_dataset=None):
        p = Path(directory)
        state = read_json(p/'bundle.json')
        schema = get_schema(state['schema'])
        if (state.get('bundle_format') != FORMAT or state.get('dataset') != schema.dataset or
            (expected_dataset is not None and schema.dataset != expected_dataset) or
            state.get('schema_sha256') != schema.fingerprint or
            state.get('method_version') != PRIMARY_PROTOCOL or
            state.get('component_versions') != COMPONENT_VERSIONS or
            set(state['thresholds']) != set(METHODS) or
            not all(np.isfinite(v) for v in state['thresholds'].values())):
            raise ValueError('Research bundle format/schema/method mismatch')
        required = {'main.txt', 'view_behavioral.txt', 'reference.npz', 'raw_knn.npz', 'demos.npz'}
        if set(state['hashes']) != required:
            raise ValueError('Research bundle inventory mismatch')
        for name, digest in state['hashes'].items():
            if Path(name).name != name or sha256(p/name) != digest:
                raise ValueError('Research bundle checksum mismatch: '+name)
        # model_str also supports Unicode workspace paths on Windows.
        main = lgb.Booster(model_str=(p/'main.txt').read_text(encoding='utf8'))
        with np.load(p/'reference.npz', allow_pickle=False) as a:
            obj = cls(main, a['X'], schema=schema, protocol=PRIMARY_PROTOCOL, config=state['config'])
            obj.rank_reference = {k: a['rank_'+k].copy() for k in RANKS}
        obj.views = {'behavioral': lgb.Booster(model_str=(p/'view_behavioral.txt').read_text(encoding='utf8'))}
        schema.check_model(obj.views['behavioral'], 'behavioral')
        for values in obj.rank_reference.values():
            if values.shape != (len(obj.reference),) or not np.isfinite(values).all() or np.any(np.diff(values)<0):
                raise ValueError('Invalid research reference ranks')
        with np.load(p/'raw_knn.npz', allow_pickle=False) as a:
            obj.raw_indices = a['indices'].copy()
            obj.raw_mean, obj.raw_scale = a['mean'].copy(), a['scale'].copy()
            z = a['reference_z'].copy()
        if (obj.raw_indices.shape != (32,) or not np.issubdtype(obj.raw_indices.dtype, np.integer) or
            len(set(obj.raw_indices)) != 32 or np.any(obj.raw_indices < 0) or np.any(obj.raw_indices >= schema.dim) or
            obj.raw_mean.shape != (32,) or obj.raw_scale.shape != (32,) or np.any(obj.raw_scale <= 0) or
            z.shape != (len(obj.reference), 32) or not all(np.isfinite(v).all() for v in (obj.raw_mean, obj.raw_scale, z))):
            raise ValueError('Invalid raw kNN state')
        obj.raw_model = NearestNeighbors(n_neighbors=min(20,len(z)-1), n_jobs=4, algorithm='ball_tree').fit(z)
        obj.thresholds = state['thresholds']
        obj.bundle_state = state
        return obj
