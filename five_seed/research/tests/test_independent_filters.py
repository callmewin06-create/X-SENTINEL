import numpy as np
from scipy import sparse
from xsentinel.revision.independent_filters import (
    fixed_removal,leaf_csr,centered_operator,spectral_removal,activation_removal)


def test_fixed_budget_ties_follow_ids_and_not_source_row_order():
    ids=np.array(['d','b','c','a']);score=np.ones(4)
    assert ids[fixed_removal(score,ids,.5)].tolist()==['a','b']
    assert len(fixed_removal(np.ones(100000),np.arange(100000).astype(str)))==5000


def test_sparse_leaf_distances_ignore_numerical_leaf_labels():
    leaves=np.array([[0,0],[1,0],[2,1],[1,1]])
    x=leaf_csr(leaves,[3,2]);other=leaves.copy();other[:,0]=np.array([2,0,1])[other[:,0]]
    y=leaf_csr(other,[3,2])
    assert sparse.isspmatrix_csr(x)
    np.testing.assert_allclose((x@x.T).toarray(),(y@y.T).toarray())


def test_centered_sparse_operator_matches_dense_and_spectral_reference():
    rng=np.random.default_rng(17);x=rng.normal(size=(80,12));x[rng.random(x.shape)<.6]=0
    a=sparse.csr_matrix(x);op,mean=centered_operator(a);center=x-x.mean(axis=0)
    v=rng.normal(size=(12,3));u=rng.normal(size=(80,2))
    np.testing.assert_allclose(op.matmat(v),center@v,atol=1e-12)
    np.testing.assert_allclose(op.rmatmat(u),center.T@u,atol=1e-12)
    ids=np.arange(80).astype(str)
    mask,info=spectral_removal(a,ids,17)
    _,_,vt=np.linalg.svd(center,full_matrices=False)
    expected=(center@vt[0])**2
    np.testing.assert_allclose(info['scores'],expected,rtol=1e-5,atol=1e-8)
    assert set(mask)==set(fixed_removal(expected,ids))


def test_degenerate_representations_keep_explicit_status_and_budget():
    ids=np.arange(100).astype(str);x=np.zeros((100,12))
    removed,info=spectral_removal(x,ids,17)
    assert len(removed)==5 and info['status']=='DEGENERATE_ZERO_VARIANCE'
    removed,info=activation_removal(sparse.csr_matrix(x),ids,17)
    assert len(removed)==0 and info['status']=='DEGENERATE_ZERO_VARIANCE'


def test_ac_removes_separated_small_cluster_without_fixed_budget():
    rng=np.random.default_rng(17)
    x=rng.normal(0,.05,(100,12));x[:10]+=10
    removed,info=activation_removal(x,np.arange(100).astype(str),17)
    assert set(removed)==set(range(10)) and info['status']=='SMALL_CLUSTER_REMOVED'
