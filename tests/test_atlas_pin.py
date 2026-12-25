import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _contract_path = (
        Path(__file__).resolve().parents[1]
        / "contracts"
        / "atlas_pin.py"
    )
    _spec = importlib.util.spec_from_file_location(
        "atlas_pin_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


def _place(name="Kyoto", country_code="JP", **overrides):
    result = {
        "id": 1857910,
        "name": name,
        "country_code": country_code,
        "latitude": 35.02107,
        "longitude": 135.75385,
        "timezone": "Asia/Tokyo",
        "country": "Japan",
        "population": 1463723,
    }
    result.update(overrides)
    return result


def test_city_name_normalization_and_unicode():
    assert _contract._clean_city_name("  São   Paulo ") == "São Paulo"


def test_city_name_rejects_empty_long_and_unsafe_values():
    for value in ("", "x" * 101, "Kyoto/JP"):
        with pytest.raises(_UserError):
            _contract._clean_city_name(value)


def test_country_code_normalization_and_validation():
    assert _contract._clean_country_code(" jp ") == "JP"

    for value in ("J", "JPN", "1P", "éé"):
        with pytest.raises(_UserError):
            _contract._clean_country_code(value)


def test_url_encoding_handles_utf8():
    assert _contract._url_encode("São Paulo") == "S%C3%A3o%20Paulo"


def test_extract_place_finds_exact_city_and_country():
    result = _contract._extract_place(
        json.dumps({"results": [_place()]}),
        "Kyoto",
        "JP",
    )

    assert result["status"] == "FOUND"
    assert result["place_id"] == 1857910
    assert result["population"] == 1463723


def test_extract_place_rejects_country_code_mismatch():
    result = _contract._extract_place(
        json.dumps({"results": [_place(country_code="US")]}),
        "Kyoto",
        "JP",
    )

    assert result["status"] == "NO_MATCH"


def test_extract_place_requires_exact_city_name():
    result = _contract._extract_place(
        json.dumps({"results": [_place(name="Kyoto Heliport")]}),
        "Kyoto",
        "JP",
    )

    assert result["status"] == "NO_MATCH"


def test_extract_place_allows_missing_population():
    result = _contract._extract_place(
        json.dumps({"results": [_place(population=None)]}),
        "Kyoto",
        "JP",
    )

    assert result["status"] == "FOUND"
    assert result["population"] is None


def test_extract_place_rejects_invalid_coordinates():
    result = _contract._extract_place(
        json.dumps({"results": [_place(latitude=99)]}),
        "Kyoto",
        "JP",
    )

    assert result is None


def test_extract_place_rejects_invalid_json_shape_and_oversized_response():
    assert _contract._extract_place("{bad", "Kyoto", "JP") is None
    assert _contract._extract_place("[]", "Kyoto", "JP") is None
    assert _contract._extract_place(
        "x" * 20001,
        "Kyoto",
        "JP",
    ) is None
