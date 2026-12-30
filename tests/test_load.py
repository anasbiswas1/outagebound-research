"""Reading the Milan records and turning them into the daily profile, on a small file in the published layout."""
import numpy as np

import load


def write_day(path, day, header=False):
    """Tab-separated rows: square, time (ms), country, sms in, sms out, call in, call out, internet."""
    t0 = 1383519600000 + day * 86_400_000                    # 2013-11-04 00:00 in Milan
    rng = np.random.default_rng(day)
    lines = ["square\ttime\tcountry\tsmsin\tsmsout\tcallin\tcallout\tinternet"] if header else []
    for k in range(144):
        for sq in (5050, 5051, 5150, 5151, 5055, 5056, 5155, 5156, 4051):
            act = 10 + 5 * np.sin(2 * np.pi * k / 144) + rng.random()
            lines.append(f"{sq}\t{t0 + k * 600_000}\t39\t1.0\t1.0\t\t\t{act:.4f}")
            lines.append(f"{sq}\t{t0 + k * 600_000}\t0\t\t\t\t\t{act / 10:.4f}")
    path.write_text("\n".join(lines) + "\n")


def test_read_and_build(tmp_path):
    frames = []
    for d in range(7):
        p = tmp_path / f"sms-call-internet-mi-2013-11-{4 + d:02d}.txt"
        write_day(p, d, header=(d == 3))
        frames.append(load.read_day(p))
    assert set(frames[0].columns) == {"square", "time", "internet"}
    assert len(frames[0]) == 144 * 9                          # country codes summed
    rel, cells, centre = load.build_profile(frames)
    assert rel.shape == (7 * 96, 7) and len(cells) == 7 and all(len(c) == 4 for c in cells)
    assert np.allclose(np.median(rel[:, 0]), 1.0)
    assert rel[:, 0].max() > 1.0 > rel[:, 0].min() > 0
