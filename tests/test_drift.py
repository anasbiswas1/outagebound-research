"""Model drift (amendment 19): the noise change applies only inside its block; the alarm's statistic."""
import numpy as np

import config as cf
import drift as dr
import world_ref as wr


def test_noise_is_raised_only_inside_the_block():
    n0 = wr.noise_w().copy()
    with dr.noise_raised(3.0):
        assert np.allclose(wr.noise_w(), n0 * 10 ** 0.3)
    assert np.allclose(wr.noise_w(), n0)


def test_cusum_alarm():
    e = [0] * 50 + [1] * 10
    s, alarms = dr.cusum(e)
    assert not [a for a in alarms if a < 50]
    assert alarms and alarms[0] == 50 + int(np.ceil(dr.CUSUM_H / (1 - dr.CUSUM_K))) - 1
    assert np.all(s >= 0)
