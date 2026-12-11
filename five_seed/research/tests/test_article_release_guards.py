"""Authoring edge cases use synthetic summaries, never held-out arrays."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from assemble_independent_article import prose_rate,statistic


def test_undefined_recall_is_not_zero():
    for value in (None,''):
        row={'recall_mean':value,'recall_sample_sd':None}
        assert prose_rate(row,'recall')=='undefined'
        assert statistic(row,'recall')=='--'
    assert prose_rate({'recall_mean':'0'},'recall')=='0.00 percent'
