"""Serialize real Detector.predict output without changing any component or threshold."""
import hashlib
import numpy as np
from xsentinel.detection.coordinate_tail import dominant_view


def input_digest(x):
    return hashlib.sha256(np.asarray(x,dtype='<f4').tobytes()).hexdigest()


def score_input(detector, x, method, scope='suite'):
    x = detector.schema.matrix(x)
    if len(x)!=1:
        raise ValueError('Exactly one vector is required')
    if method not in detector.thresholds:
        raise ValueError('Unknown method for this bundle')
    if scope not in ('selected','suite'): raise ValueError('Unknown computation scope')
    selected=scope=='selected' and detector.protocol=='xsentinel-primary-v2' and not detector.enable_m5
    scores,flags,details,elapsed = (detector.predict_selected(x,method) if selected else detector.predict(x))
    p = float(details['malware_probability'][0])
    return {
        'dataset':detector.schema.dataset, 'schema':detector.schema.version,
        'protocol':detector.protocol, 'method':method,
        'malware_probability':p,
        'malware_threshold':float(detector.config['malware_threshold']),
        'explanation_version':'vi-results-v2',
        'main_classification':'MALWARE' if p>=detector.config['malware_threshold'] else 'BENIGN',
        'backdoor_alert':bool(flags[method][0]),
        'decision':'alert' if flags[method][0] else 'pass', 'elapsed_ms':elapsed,
        'computation_scope':'selected' if selected else 'suite',
        'computed_methods':list(scores),
        'not_computed_methods':[k for k in detector.thresholds if k not in scores],
        'phase_timings_ms':details.get('phase_timings_ms',{}),
        'scores':[{'Method':k,'Score':float(v[0]),'Threshold':float(detector.thresholds[k]),
                   'Flagged':bool(flags[k][0])} for k,v in scores.items()],
        'view_contributions':{k:float(v[0]) for k,v in details['view_contributions'].items()},
        'dominant_view':dominant_view(details['view_contributions'])[0],
        'view_dimensions':{k:len(cols) for k,cols in detector.schema.views.items()},
        'view_signed_shap':{k:float(v[0]) for k,v in details['view_signed_shap'].items()},
        'view_predictions':{k:float(v[0]) for k,v in details['view_predictions'].items()},
        'top_features':[{'Feature index':int(j),'Feature name':detector.schema.names[j],
                         'Feature value':float(x[0,j]),'SHAP':float(details['phi'][0,j])}
                        for j in details['top_features'][0]],
    }
