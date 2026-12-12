from scripts.c6_generalization_audit import audit


def test_c6_is_bounded_and_independent():
    payload = audit()
    assert payload["independent_implementation"] is True
    assert payload["verdict"] == "B2_GENERALIZATION_BOUNDED"
    for row in payload["worlds"].values():
        assert row["gain"] == 0.0
        assert row["new_mae"] == row["old_mae"]
        assert len(row["new_probes"]) <= 1