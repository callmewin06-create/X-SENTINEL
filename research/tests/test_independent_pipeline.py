import json
import numpy as np
import pytest
from xsentinel.revision.independent_filters import silhouette_sample,METHODS
from xsentinel.revision.independent_pipeline import lock,filter_coverage,counted
from xsentinel.revision.study_contract import CELLS


@pytest.mark.parametrize('sizes',[(2,99998),(99998,2),(2,2),(4999,5001),(100,100)])
def test_silhouette_sample_respects_hard_budget_and_both_clusters(sizes):
    c=np.repeat([0,1],sizes);ids=np.arange(len(c)).astype(str)
    a=silhouette_sample(c,ids,17)
    assert len(a)==min(5000,len(c)) and len(set(a))==len(a)
    assert min(np.bincount(c[a]))>=2
    np.testing.assert_array_equal(a,silhouette_sample(c,ids,17))


def test_identity_prevents_wrong_data_reuse(tmp_path):
    p=tmp_path/'lock.json';lock(p,{'data_hash':'a','mask_hash':'b'})
    lock(p,{'data_hash':'a','mask_hash':'b'})
    with pytest.raises(ValueError):lock(p,{'data_hash':'c','mask_hash':'b'})


def test_filter_completeness_does_not_accept_missing_outcomes(tmp_path):
    registry=[dict(cell=cell,label=label,fingerprint=None) for cell in CELLS for label in ('static','reduced_oracle')]
    with pytest.raises(FileNotFoundError):filter_coverage(tmp_path,registry)
    for row in registry:
        for method in METHODS:
            p=tmp_path/'filters'/row['cell']/row['label']/method/'RESULT.json';p.parent.mkdir(parents=True)
            p.write_text(json.dumps(dict(endpoint=row,method=method,status='N_A_NO_VALID_ATTACK')))
    assert len(filter_coverage(tmp_path,registry))==120
    p.write_text(json.dumps(dict(endpoint=row,method=method,status='INCOMPLETE_INFRASTRUCTURE')))
    with pytest.raises(ValueError):filter_coverage(tmp_path,registry)


def test_empty_denominator_is_not_zero_rate():
    assert counted([])['rate'] is None and counted([])['pointwise_cp95'] is None
    assert counted([False,False])['rate']==0
