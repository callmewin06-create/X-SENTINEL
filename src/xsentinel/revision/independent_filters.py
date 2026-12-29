"""Class-conditional LightGBM sanitization adaptations; never accepts poison IDs.

Spectral: https://proceedings.neurips.cc/paper_files/paper/2018/file/280cf18baf4311c92aa5a042336587d3-Paper.pdf
AC: https://ceur-ws.org/Vol-2301/paper_18.pdf
These SHAP/leaf representations are adaptations, not neural-activation replicas.
"""
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import LinearOperator,svds
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits
from xsentinel.revision.windows_threadpools import configure
configure()

METHODS=('random','if32','spectral_shap','spectral_leaf','ac_shap','ac_leaf')
RECIPE={
    'version':'independent-training-filters-v1',
    'fit_class':'benign-labelled only; all malware-labelled rows retained',
    'access':'suspicious model, possibly poisoned Fit, and allowed oracle Reference; no Conf/Final',
    'fixed_budget':'floor(.05*n_benign), exact score ties by ascending source ID',
    'random_seed':'seed + 1000003, independent from poison selector seed',
    'if32':'Top32 mean-absolute native SHAP on500 trusted Reference, tie by feature index; IF on32 raw poisoned benign Fit columns',
    'if_parameters':dict(n_estimators=200,max_samples=256,max_features=1.0,bootstrap=False,
                         contamination='auto',n_jobs=4),
    'shap':'native signed margin TreeSHAP, class-conditioned, mean centered, no per-coordinate scaling',
    'leaf':'sparse tree-specific one-hot, one unit per tree, constant scale1/sqrt(n_trees); mean centered',
    'spectral':'leading right singular vector of centered benign representation; squared projection; fixed5% removal',
    'spectral_adaptation':'fixed removal budget instead of original1.5*epsilon; neural activations replaced by SHAP/leaf',
    'svd':dict(solver='arpack',tol=1e-6,maxiter=1000,seed='cell seed',dtype='float64 reductions',batch=512),
    'ac':'top10 nonzero centered PCA components, KMeans(k=2,n_init=10,max_iter=300,random_state=cell seed)',
    'ac_rule':'remove smaller cluster iff size<half and sampled silhouette>=.15; no fixed removal budget',
    'ac_silhouette':'at most5000 ID-order rows; proportional two-cluster allocation clamped to preserve at least2 per cluster',
    'ac_adaptation':'PCA rather than ICA; silhouette/smaller-cluster rule rather than exclusionary retraining',
    'degeneracy':'spectral zero variance=>zero tied scores and exact ID tie budget; AC rank0/equal clusters/singleton=>no removal with reason',
    'poison_truth':'not an algorithm input; evaluator only after masks are sealed',
}


def fixed_removal(scores,ids,fraction=.05):
    scores=np.asarray(scores,dtype=float);ids=np.asarray(ids).astype(str)
    if scores.ndim!=1 or scores.shape!=ids.shape or not np.isfinite(scores).all():
        raise ValueError('Finite paired scores and IDs required')
    if len(set(ids))!=len(ids) or not 0<=fraction<=1:raise ValueError('Unique IDs and valid fraction required')
    return np.lexsort((ids,-scores))[:int(np.floor(fraction*len(ids)))]


def leaf_csr(leaves,leaf_counts):
    """Tree-specific categories; numerical leaf IDs never imply distance."""
    leaves=np.asarray(leaves);counts=np.asarray(leaf_counts,dtype=np.int64)
    if (leaves.ndim!=2 or leaves.shape[1]!=len(counts) or not len(counts)
        or np.any(counts<1) or np.any(leaves!=np.floor(leaves))
        or np.any(leaves<0) or np.any(leaves>=counts)):
        raise ValueError('Invalid tree leaf categories')
    n,t=leaves.shape;offset=np.r_[0,np.cumsum(counts)[:-1]]
    indices=(leaves+offset).astype(np.int32).ravel()
    indptr=np.arange(n+1,dtype=np.int64)*t
    return sparse.csr_matrix((np.full(n*t,1/np.sqrt(t),dtype=np.float32),indices,indptr),
                             shape=(n,int(counts.sum())))


def centered_operator(x,batch=512):
    """Centered matrix products without materializing dense centered CSR/SHAP."""
    n,d=x.shape
    if min(n,d)<2:raise ValueError('Nontrivial matrix required')
    if sparse.issparse(x):
        if not np.isfinite(x.data).all():raise ValueError('Nonfinite sparse representation')
        mean=np.asarray(x.mean(axis=0,dtype=np.float64)).ravel()
    else:
        total=np.zeros(d,dtype=np.float64)
        for j in range(0,n,batch):
            block=np.asarray(x[j:j+batch],dtype=np.float64)
            if not np.isfinite(block).all():raise ValueError('Nonfinite SHAP representation')
            total+=block.sum(axis=0)
        mean=total/n
    def matmat(v):
        v=np.asarray(v,dtype=np.float64);result=np.empty((n,v.shape[1]))
        correction=mean@v
        for j in range(0,n,batch):result[j:j+batch]=x[j:j+batch]@v-correction
        return result
    def rmatmat(v):
        v=np.asarray(v,dtype=np.float64);result=np.zeros((d,v.shape[1]))
        for j in range(0,n,batch):result+=x[j:j+batch].T@v[j:j+batch]
        return result-mean[:,None]*v.sum(axis=0)
    return LinearOperator((n,d),matvec=lambda v:matmat(v.reshape(-1,1)).ravel(),
                          rmatvec=lambda v:rmatmat(v.reshape(-1,1)).ravel(),
                          matmat=matmat,rmatmat=rmatmat,dtype=np.float64),mean


def project(x,k,seed):
    op,mean=centered_operator(x)
    k=min(k,min(op.shape)-1)
    # A constant representation has no spectral direction. Avoid passing a
    # zero operator into ARPACK, which can otherwise fail instead of returning0.
    energy=0.
    for j in range(0,x.shape[0],512):
        block=x[j:j+512]
        if sparse.issparse(block):
            b=block.astype(np.float64)
            energy+=float(b.multiply(b).sum())-2*float(np.asarray(b.sum(axis=0)).ravel()@mean)+len(block.indptr[:-1])*float(mean@mean)
        else:energy+=float(np.sum((np.asarray(block,dtype=np.float64)-mean)**2))
    if energy<=1e-12:
        return np.zeros((x.shape[0],k)),np.zeros(k),np.zeros((k,x.shape[1])),mean
    with threadpool_limits(limits=4):
        u,s,vt=svds(op,k=k,which='LM',solver='arpack',tol=1e-6,maxiter=1000,
                    v0=np.random.default_rng(seed).normal(size=min(op.shape)))
    order=np.argsort(-s);s=s[order];vt=vt[order]
    for row in vt:
        if row[np.argmax(np.abs(row))]<0:row*=-1
    return op.matmat(vt.T),s,vt,mean


def spectral_removal(x,ids,seed):
    z,s,v,mean=project(x,1,seed)
    degenerate=bool(s[0]<=1e-12)
    scores=np.zeros(x.shape[0]) if degenerate else z[:,0]**2
    return fixed_removal(scores,ids),dict(scores=scores,singular_values=s,
              components=v,mean=mean,status='DEGENERATE_ZERO_VARIANCE' if degenerate else 'SCORED')


def silhouette_sample(cluster,ids,seed,limit=5000):
    cluster=np.asarray(cluster);ids=np.asarray(ids).astype(str)
    counts=np.bincount(cluster,minlength=2)
    if len(counts)!=2 or counts.min()<2 or limit<4:raise ValueError('Two nontrivial clusters required')
    budget=min(limit,len(cluster))
    first=int(np.floor(budget*counts[0]/len(cluster)))
    first=max(2,budget-int(counts[1]),min(first,int(counts[0]),budget-2))
    sizes=(first,budget-first);rng=np.random.default_rng(seed);chosen=[]
    for label,size in enumerate(sizes):
        rows=np.flatnonzero(cluster==label);rows=rows[np.argsort(ids[rows])]
        chosen.extend(rng.choice(rows,size,replace=False).tolist())
    return np.asarray(sorted(chosen))


def activation_removal(x,ids,seed):
    z,s,v,mean=project(x,10,seed);active=s>max(1e-12,s.max()*1e-10)
    info=dict(singular_values=s,components=v,mean=mean)
    if not active.any():return np.empty(0,dtype=int),dict(info,status='DEGENERATE_ZERO_VARIANCE')
    z=z[:,active]
    with threadpool_limits(limits=4):
        cluster=KMeans(n_clusters=2,n_init=10,max_iter=300,random_state=seed).fit_predict(z)
    counts=np.bincount(cluster,minlength=2);info.update(cluster=cluster,counts=counts)
    if counts.min()<2 or counts[0]==counts[1]:
        return np.empty(0,dtype=int),dict(info,status='NO_UNAMBIGUOUS_CLUSTER')
    chosen=silhouette_sample(cluster,ids,seed)
    with threadpool_limits(limits=4):silhouette=float(silhouette_score(z[chosen],cluster[chosen]))
    info.update(silhouette=silhouette,silhouette_rows=chosen)
    if silhouette<.15:return np.empty(0,dtype=int),dict(info,status='NO_SUSPICIOUS_CLUSTER')
    return np.flatnonzero(cluster==int(np.argmin(counts))),dict(info,status='SMALL_CLUSTER_REMOVED')
