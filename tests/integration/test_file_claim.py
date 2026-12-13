from kalmetra.adapters.outbound.f1pcap.file_claim import try_claim


def test_a_file_has_only_one_claim_at_a_time(tmp_path):
    recording = tmp_path / "a.f1pcap.part"

    first = try_claim(recording)
    second = try_claim(recording)

    assert first is not None and second is None
    first.release()


def test_a_released_file_can_be_claimed_again_and_leaves_nothing_behind(tmp_path):
    recording = tmp_path / "a.f1pcap.part"
    try_claim(recording).release()

    again = try_claim(recording)
    assert again is not None
    again.release()

    assert list(tmp_path.iterdir()) == []


def test_claims_on_different_files_do_not_block_each_other(tmp_path):
    first = try_claim(tmp_path / "a.f1pcap.part")
    second = try_claim(tmp_path / "b.f1pcap.part")

    assert first is not None and second is not None
    first.release()
    second.release()
