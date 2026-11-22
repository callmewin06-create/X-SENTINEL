"""Add the locked raw-kNN comparator without rewriting existing history."""
from alembic import op

revision = '0003_research_scores'
down_revision = '0002_primary_scores'
branch_labels = depends_on = None


def upgrade():
    op.drop_constraint(op.f('ck_detector_scores_detector_code_allowed'), 'detector_scores', type_='check')
    op.create_check_constraint(op.f('ck_detector_scores_detector_code_allowed'), 'detector_scores',
        "detector_code IN ('M1','M2','M3','M4','M5','TADR','STRIP','M3_view_mass','M4_shap_behavioral_conflict','M4_prob_gap','X_primary_reduced','X_primary_full','raw_knn_top32')")


def downgrade():
    raise RuntimeError('Research history requires revision 0003; restore a pre-migration backup to roll back')
