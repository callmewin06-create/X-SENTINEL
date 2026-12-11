"""Declared defender-score oracle, isolated from Confirmation/Final inputs.

Ref/Cal adaptively reused during attack search: no independent FPR guarantee.
"""
import math
import numpy as np
from xsentinel.attacks.sequential import ranking as legacy_ranking
from xsentinel.revision.reviewer_core import CoreScorer


class ReducedOracle:
    def __init__(self, reference, calibration, schema):
        if reference.ndim!=2 or calibration.ndim!=2 or reference.shape!=(500,schema.dim) or calibration.shape!=(2000,schema.dim):
            raise ValueError('Exact declared benign oracle pools required')
        self.reference=reference;self.calibration=calibration;self.schema=schema

    def query(self,model,search):
        if len(search)!=1000:raise ValueError('Fixed 1000 eligible Search inputs required')
        scorer=CoreScorer(model,self.schema).fit_reference(self.reference)
        scorer.calibrate(self.calibration)
        scores,p=scorer.score(search,batch=128)
        tau=scorer.thresholds['X_primary_reduced']
        alerts=scores['X_primary_reduced']>tau
        return dict(joint_reduced_evasion=float(np.mean((p<.5)&~alerts)),
                    mean_reduced=float(np.mean(scores['X_primary_reduced'])),
                    mean_vmc=float(np.mean(scores['M3_view_mass'])),oracle_threshold=float(tau),
                    oracle_search_rows=len(search),oracle_reference_rows=500,oracle_calibration_rows=2000)


def ranking(metrics,arm,digest):
    if arm!='reduced_oracle':return legacy_ranking(metrics,arm,digest)
    joint=metrics['joint_reduced_evasion']
    if not math.isfinite(joint) or not 0<=joint<=1:raise ValueError('Invalid joint evasion objective')
    baseline=legacy_ranking(metrics,'asr_only',digest)
    if baseline[0]:return baseline
    return (0,-joint,-metrics['asr'],-metrics['paired_gain'],digest)


from xsentinel.attacks.sequential import canonical, fingerprint, propose
def run_search(initial,catalogue,evaluate,*,arm,seed,budget=16,on_step=None):
    """Each arm has its own feedback-dependent incumbent and logical budget.

    Exact duplicate proposals are rejected before evaluation, not counted as new
    trials. Callback/cache owns fit reuse with complete provenance. No infeasible
    fallback winner is returned. Persist each step via on_step for auditability.
    """
    if not isinstance(budget,int) or budget<1:
        raise ValueError('Positive explicit candidate budget required')
    if arm not in ('asr_only','vmc_aware','reduced_oracle'):
        raise ValueError('Unknown search arm')
    initial=canonical(*zip(*initial))
    catalogue={int(j):np.unique(np.asarray(v,dtype=np.float32)) for j,v in catalogue.items()}
    if any(len(v)<2 or not np.isfinite(v).all() for v in catalogue.values()):
        raise ValueError('Catalogue must contain finite varying features')
    if any(j not in catalogue or np.float32(v) not in catalogue[j] for j,v in initial):
        raise ValueError('Initialization outside observed value catalogue')
    rng=np.random.default_rng(seed); rows=[]; seen=set(); incumbent=initial; best=None
    for step in range(budget):
        if step==0:
            candidate=initial
        else:
            for attempt in range(10000):
                candidate=propose(incumbent,catalogue,rng)
                if fingerprint(candidate) not in seen: break
            else:
                raise RuntimeError('Unique proposal pool exhausted before budget completion')
        digest=fingerprint(candidate); parent=fingerprint(incumbent)
        metrics=evaluate(candidate,digest)
        key=ranking(metrics,arm,digest)
        seen.add(digest)
        if best is None or key<best:
            incumbent=candidate; best=key
        row={'step':step,'fingerprint':digest,'parent':None if step==0 else parent,
             'trigger':candidate,'metrics':metrics,'incumbent':fingerprint(incumbent)}
        rows.append(row)
        if on_step: on_step(row)
    feasible=[r for r in rows if ranking(r['metrics'],arm,r['fingerprint'])[0]==0]
    winner=min(feasible,key=lambda r:ranking(r['metrics'],arm,r['fingerprint'])) if feasible else None
    return {'status':'SELECTED_ON_SEARCH' if winner else 'NO_VALID_ATTACK',
            'arm':arm,'budget_completed':budget,'selected':winner,'trajectory':rows}
