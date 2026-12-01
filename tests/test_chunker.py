from app import chunker
from conftest import write_speechlike_wav


def test_plan_cuts_at_silence(tmp_path):
    wav = write_speechlike_wav(tmp_path / "a.wav", seconds=9.0)
    ranges = chunker.plan(wav, max_s=4, min_s=1, search_s=1)
    assert len(ranges) >= 2
    assert ranges[0][0] == 0
    assert ranges[-1][1] == 9000
    first_cut = ranges[0][1]
    assert 3800 <= first_cut <= 4300, first_cut


def test_plan_is_contiguous_and_bounded(tmp_path):
    wav = write_speechlike_wav(tmp_path / "b.wav", seconds=13.0, silences=())
    ranges = chunker.plan(wav, max_s=4, min_s=1, search_s=1)
    for (start, end), (next_start, _) in zip(ranges, ranges[1:]):
        assert end == next_start
    assert all(0 < end - start <= 5000 for start, end in ranges)
    assert ranges[-1][1] == 13000


def test_plan_short_file_single_chunk(tmp_path):
    wav = write_speechlike_wav(tmp_path / "c.wav", seconds=2.0)
    assert chunker.plan(wav, max_s=300) == [(0, 2000)]


def test_six_minute_file_splits_with_tail(tmp_path):
    wav = write_speechlike_wav(tmp_path / "d.wav", seconds=346, silences=((299, 301),))
    ranges = chunker.plan(wav)
    assert len(ranges) == 2
    assert ranges[-1][1] == 346000
    assert ranges[-1][1] - ranges[-1][0] >= 30_000
