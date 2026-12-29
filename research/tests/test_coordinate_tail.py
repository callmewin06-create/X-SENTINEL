import numpy as np
import pytest

from xsentinel.detection.coordinate_tail import CoordinateTail, dominant_view
from xsentinel.dashboard_presentation import explain_result


def test_empirical_tail_and_ties():
    s = CoordinateTail([[0, 0], [1, 1], [-2, 2]])
    np.testing.assert_allclose(s.score([[0,0], [2,-2], [3,-3]]),
                               [0,np.log(2),np.log(4)])


def test_top_ten_and_zero():
    s = CoordinateTail(np.zeros((5, 12)))
    assert s.score(np.zeros((1,12)))[0] == 0
    assert s.score([[2]*10+[0,0]])[0] == pytest.approx(np.log(6))
    with pytest.raises(ValueError):
        s.score([[1]])
    with pytest.raises(ValueError):
        CoordinateTail([[np.nan]])


def test_view_summary():
    assert dominant_view({'a':[0,.5,.7],'b':[0,.5,.3]}).tolist() == ['none','tie','a']


@pytest.mark.parametrize('m,expected', [(0,'Không có'), (.5,'cùng đạt')])
def test_old_history_does_not_invent_winner(m,expected):
    record = dict(method='X_primary_reduced', malware_probability=.4, malware_threshold=.5,
                  main_classification='BENIGN',backdoor_alert=False,
                  scores=[dict(Method='X_primary_reduced',Score=.1,Threshold=.5)],
                  view_contributions={'a':m,'b':m},dataset='EMBER2018')
    assert expected in explain_result(record)['signal_lines'][0]


def test_separated_controls():
    from audit_filter_budgets import controls
    rows = list(controls(17))
    assert len(rows)==4
    assert all(r['minority_found']==40 for r in rows)

