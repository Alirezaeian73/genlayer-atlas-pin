# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import math


MAX_RESPONSE_LENGTH = 20000


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _clean_city_name(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("City name must be text")

    name = " ".join(value.strip().split())
    if not name or len(name) > 100:
        raise gl.vm.UserError("Enter a city name between 1 and 100 characters")

    allowed_punctuation = " .'-"
    if any(not (char.isalnum() or char in allowed_punctuation) for char in name):
        raise gl.vm.UserError(
            "Use letters, numbers, spaces, periods, apostrophes, or hyphens"
        )

    return name


def _clean_country_code(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("Country code must be text")

    code = value.strip().upper()
    if len(code) != 2 or not code.isascii() or not code.isalpha():
        raise gl.vm.UserError("Use a two-letter country code, for example JP")

    return code


def _url_encode(value: str) -> str:
    safe = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    encoded = []

    for byte in value.encode("utf-8"):
        if byte in safe:
            encoded.append(chr(byte))
        else:
            encoded.append("%%%02X" % byte)

    return "".join(encoded)


def _extract_place(payload_text: str, requested_name: str, country_code: str):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    results = payload.get("results", [])
    if not isinstance(results, list):
        return None

    requested_normalized = " ".join(requested_name.lower().split())

    for place in results[:10]:
        if not isinstance(place, dict):
            return None

        name = place.get("name")
        result_country_code = place.get("country_code")

        if not isinstance(name, str) or not isinstance(result_country_code, str):
            continue

        if (
            " ".join(name.lower().split()) != requested_normalized
            or result_country_code.upper() != country_code
        ):
            continue

        place_id = place.get("id")
        latitude = place.get("latitude")
        longitude = place.get("longitude")
        timezone = place.get("timezone")
        country = place.get("country")
        population = place.get("population")

        if (
            isinstance(place_id, bool)
            or not isinstance(place_id, int)
            or place_id <= 0
        ):
            return None

        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (int, float))
            or not math.isfinite(latitude)
            or latitude < -90
            or latitude > 90
        ):
            return None

        if (
            isinstance(longitude, bool)
            or not isinstance(longitude, (int, float))
            or not math.isfinite(longitude)
            or longitude < -180
            or longitude > 180
        ):
            return None

        if not isinstance(timezone, str) or not isinstance(country, str):
            return None

        if population is not None and (
            isinstance(population, bool)
            or not isinstance(population, int)
            or population < 0
        ):
            return None

        return {
            "status": "FOUND",
            "requested_name": requested_name,
            "country_code": country_code,
            "place_id": place_id,
            "name": name,
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "country": country,
            "population": population,
        }

    return {
        "status": "NO_MATCH",
        "requested_name": requested_name,
        "country_code": country_code,
        "results_total": len(results),
    }


class AtlasPin(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_place(self, city_name: str, country_code: str) -> u256:
        city_name = _clean_city_name(city_name)
        country_code = _clean_country_code(country_code)

        source_url = (
            "https://geocoding-api.open-meteo.com/v1/search"
            "?name="
            + _url_encode(city_name)
            + "&count=10&language=en&format=json&countryCode="
            + country_code
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            place = _extract_place(response_text, city_name, country_code)
            if place is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            place["source_sha256"] = hashlib.sha256(
                response_text.encode("utf-8")
            ).hexdigest()

            return _json(place)

        principle = (
            "Inspect the Open-Meteo Geocoding API JSON. Both evaluations must "
            "agree on status, requested city name, and country code. For FOUND, "
            "require agreement on place ID, exact city name, latitude, longitude, "
            "timezone, country, and population. For NO_MATCH, require agreement "
            "on the requested name, country code, and results count. Do not infer "
            "or invent place data."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        place_id = None
        canonical_name = ""
        latitude = None
        longitude = None
        timezone = ""
        country = ""
        population = None
        results_total = None
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "NO_MATCH"
                and observed.get("requested_name") == city_name
                and observed.get("country_code") == country_code
                and isinstance(observed.get("results_total"), int)
                and not isinstance(observed.get("results_total"), bool)
                and observed.get("results_total") >= 0
            ):
                status = "NO_MATCH"
                results_total = observed.get("results_total")
                source_sha256 = observed.get("source_sha256", "")

            elif (
                observed_status == "FOUND"
                and observed.get("requested_name") == city_name
                and observed.get("country_code") == country_code
                and isinstance(observed.get("place_id"), int)
                and not isinstance(observed.get("place_id"), bool)
                and observed.get("place_id") > 0
                and isinstance(observed.get("name"), str)
                and isinstance(observed.get("latitude"), (int, float))
                and not isinstance(observed.get("latitude"), bool)
                and math.isfinite(observed.get("latitude"))
                and isinstance(observed.get("longitude"), (int, float))
                and not isinstance(observed.get("longitude"), bool)
                and math.isfinite(observed.get("longitude"))
                and isinstance(observed.get("timezone"), str)
                and isinstance(observed.get("country"), str)
                and (
                    observed.get("population") is None
                    or (
                        isinstance(observed.get("population"), int)
                        and not isinstance(observed.get("population"), bool)
                        and observed.get("population") >= 0
                    )
                )
            ):
                status = "RECORDED"
                place_id = observed.get("place_id")
                canonical_name = observed.get("name", "")
                latitude = observed.get("latitude")
                longitude = observed.get("longitude")
                timezone = observed.get("timezone", "")
                country = observed.get("country", "")
                population = observed.get("population")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "requested_name": city_name,
            "requested_country_code": country_code,
            "place_id": place_id,
            "name": canonical_name,
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "country": country,
            "population": population,
            "results_total": results_total,
            "source_name": "Open-Meteo Geocoding API",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "This record contains informational geocoding data from "
                "Open-Meteo. Place names, coordinates, and population figures "
                "may be incomplete or change. It is not an official address "
                "or navigation service."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
