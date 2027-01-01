import copy

import pytest

from pairs.config import load_config, symbols, validate


def test_shipped_config_is_valid():
    cfg = load_config()
    assert 10 <= len(cfg["pairs"]) <= 20
    assert len(symbols(cfg)) == 2 * len(cfg["pairs"])


@pytest.mark.parametrize("section,key,value", [
    ("trading", "stop_z", 1.0),
    ("sizing", "gross_per_pair", 0.5),
    ("periods", "holdout", ["2022-06-01", "2026-12-31"]),
])
def test_bad_settings_are_rejected(section, key, value):
    cfg = copy.deepcopy(load_config())
    cfg[section][key] = value
    with pytest.raises(ValueError):
        validate(cfg)
