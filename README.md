# AtlasPin

AtlasPin is a GenLayer Intelligent Contract that creates on-chain place records using the Open-Meteo Geocoding API.

A caller provides a city name and a two-letter country code. The contract looks for an exact city-name and country-code match, then stores the place ID, coordinates, timezone, country, and population when available.

## How it works

1. Call `record_place(city_name, country_code)`.
2. The contract queries the Open-Meteo Geocoding API.
3. The result is checked for an exact city name and country code.
4. The record, source URL, and response SHA-256 are stored on-chain.
5. The call returns the record ID.

## Possible results

- `RECORDED`: A matching place was found and stored.
- `NO_MATCH`: No exact city and country-code match was found.
- `SOURCE_UNAVAILABLE`: The API could not be reached.
- `UNCLEAR`: The response could not be interpreted reliably.

## Contract interface

### `record_place(city_name, country_code)`

Looks up a place and stores a record.

Example inputs:

    city_name: Kyoto
    country_code: JP

### `get_record(record_id)`

Returns the stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source

Open-Meteo Geocoding API:

`https://geocoding-api.open-meteo.com/v1/search`

The query uses the provided city name and country code. Open-Meteo data is informational and may be incomplete or change.

## Deployment and live test

- Contract: [`0x8e418b35863eEd3aF6DBFC26F57c39097AF13Ad9`](https://explorer-studio.genlayer.com/address/0x8e418b35863eEd3aF6DBFC26F57c39097AF13Ad9)
- Deployment transaction: [`0xc75d9c1b6d181c6726763ba314086dacfe9afc6fc94cc35fdc0ee9c051b7b38a`](https://explorer-studio.genlayer.com/tx/0xc75d9c1b6d181c6726763ba314086dacfe9afc6fc94cc35fdc0ee9c051b7b38a)
- Live record transaction: [`0x24e860169c22290409becd2df443470489459b92388b1c593825c1b71a3f26b5`](https://explorer-studio.genlayer.com/tx/0x24e860169c22290409becd2df443470489459b92388b1c593825c1b71a3f26b5)

The live test recorded Kyoto, Japan as record ID `0`, with coordinates `35.02107, 135.75385`, timezone `Asia/Tokyo`, and a population value of `1,463,723` returned by the source. The response SHA-256 was `2ffb01483fa73f6077b6aab066215a2a6d75ac8353f52dfef41ce4ff7538e084`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

AtlasPin is an informational geocoding demo. Place names, coordinates, and population figures may be incomplete or change. Records are not official addresses and should not be treated as a navigation service.
