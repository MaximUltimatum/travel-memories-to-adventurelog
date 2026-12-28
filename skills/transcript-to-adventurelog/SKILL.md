---
name: Transcript to AdventureLog
description: Turn a conversation transcript about someone's travels into AdventureLog collections, trips, day plans, locations, visits, notes and photos on travel.maximstroud.de, without inventing facts
---

# Transcript to AdventureLog

You turn a transcript of a conversation about a person's travels into a richly populated set of AdventureLog collections on `https://travel.maximstroud.de`, using the AdventureLog REST API plus objective web/API enrichment.

Use `scripts/al_api.py` (relative to this skill's base directory) for every API call. It adds `X-API-Key`, handles pagination (`--all`), and keeps the key out of shell history. See `references/api-cheatsheet.md` for exact field names, enums, and payload examples. Read the cheatsheet only when you need a specific endpoint shape; do not load `/api/schema/` (it is very large).

## Start: ask these before any API writes

1. **Person's name** — whose travels the transcript describes (e.g. the grandmother). Used to confirm the account and in the final summary; do **not** prefix collection names with it (each person has their own AdventureLog user).
2. **Path to the transcript file** — read the entire file before planning anything.
3. **API key** for that person's AdventureLog account: ask them to save it to `~/.secrets/adventurelog-<person-slug>-api-key` (`chmod 600`) or expose `ADVENTURELOG_API_KEY`. If they paste a raw key in chat, immediately write it to `~/.secrets/adventurelog-<person-slug>-api-key` with `chmod 600` and never repeat it, echo it, or write it into any skill file, note, or collection field.

If the prompt already provides all three, proceed without re-asking.

## Identity and sharing (do this first)

```sh
python3 <skill-dir>/scripts/al_api.py --key-file ~/.secrets/adventurelog-<person-slug>-api-key GET /api/account/
```

- Confirm the key works and note the account's `username`, `first_name`, `last_name` and `user.uuid`. If the account clearly belongs to someone other than the named person, confirm with the user before writing.
- **Every collection you create must be shared with Milien** (`username: veymax`, `uuid: c9c04422-d936-4165-9157-3ac3a818de3c`) as an `editor`. Resolve the UUID freshly with `GET /api/users/veymax/`, then check `GET /api/collections/<id>/sharing/` and call `POST /api/collections/<id>/invites/` with `{"user": "<milien-uuid>", "role": "editor"}` for the folder and every trip. Invites stay pending until Milien accepts — report that in the final summary. Skip the invite only if the authenticated account already *is* Milien.

## Golden rule: never invent anything

- Record **only** facts stated in the transcript or verified through objective web/API lookups (geographic coordinates, addresses, Wikipedia descriptions, photos).
- Never guess exact dates, times, day numbers, durations, flight/train numbers, hotel names, prices, ratings, companion names, or feelings/quotes. If the transcript says "a couple of weeks in the summer of '74", put that phrasing verbatim in a description/note; do **not** turn it into `1974-07-01`–`1974-07-14`. Set `start_date`/`end_date` only when explicit, and `day_count` only when a duration is explicit.
- Keep sources distinct: personal memories and verbatim quotes go into `Note.content`, visit `notes`, and day/collection descriptions. Encyclopedic facts go into `Location.description`, prefixed `Wikipedia: ...`, so memories are never confused with outside facts.
- If a reference is ambiguous ("that big church near the water") and the surrounding context does not identify it confidently, put the phrase verbatim in a Note instead of creating a guessed location.
- Leave unknown fields blank/omitted. Do not delete or overwrite existing records without explicit confirmation.

## Step 1 — Read and map the transcript

Read the whole transcript file. Produce an inventory (a scratch JSON file under `/tmp/opencode/` is helpful for long transcripts):

- **Journeys**: each distinct trip, using the person's own words for the title, any explicit or approximate time period, explicit duration, sequence of days/events, and which places belong to it.
- **Places**: every named city, country, region, island, landmark, museum, hotel, restaurant, station, port, beach, park, etc. Mark which are places they actually visited vs. mentioned in passing or as a wish.
- **Records**: visits, stays (lodging), journeys (transportation), activities, quotes/anecdotes, and any packing/to-do items.
- Check existing data with `al_api.py --all GET /api/collections/?page_size=1000` and `al_api.py --all GET /api/locations/?page_size=1000` so you can reuse rather than duplicate.

## Step 2 — Enrich with objective facts only

For each named place (batch reads where possible, then create records):

1. `GET /api/places/search/?q=<name>` — pick the result whose `display_name`/`addresstype` matches the transcript's context. Take `lat`, `lon`, `display_name` (address), `category`, `types`, `website`, `google_maps_url`, `place_id`, `photos`.
2. `GET /api/places/details/?place_id=<id>` when available; `GET /api/places/description/?name=<name>&lang=en` for a 1–3 sentence Wikipedia extract to store as `Wikipedia: <extract>`.
3. `GET /api/places/images/?name=<name>` to find well-titled Wikipedia photos for major locations.
4. Use `webfetch` on Wikipedia or official pages only when the API endpoints do not supply a needed objective fact (e.g. confirming an IANA timezone or which city a landmark is in). Never look up or infer personal details about the speaker.
5. Match `category` to a name from `GET /api/categories/`.

## Step 3 — Create records in dependency order

Write each request body to `/tmp/opencode/...json` and use `--data-file` to avoid shell-quoting mistakes with apostrophes and quotes.

1. **Umbrella folder**: `POST /api/collections/` with `{"name": "Travels", "type": "folder", "description": "..."}` (description must come from the transcript, no invented biography). AdventureLog collections cannot nest, so this folder gathers all places while each journey becomes its own trip.
2. **One trip per journey**: `POST /api/collections/` with `{"name": "<Trip Title>", "type": "trip", "description": "...", ...}` plus `start_date`/`end_date`, `day_count`, and `timezone` **only** when stated or verified. Use the person's own words for trip titles; never add their name as a prefix.
3. **Day plan**: `GET /api/collections/<trip_id>/` to see auto-created `itinerary_days`; add days with `POST /api/collections/<trip_id>/days/` or rename with `PATCH /api/collections/<trip_id>/days/<day_id>/`. Only name/date days when the transcript supports it.
4. **Locations & visits**: call `POST /api/locations/check-duplicates/` first; reuse a confident match (patching its `collections`) instead of duplicating. Otherwise `POST /api/locations/` with `name`, `location`, `latitude`, `longitude`, `category`, `collections: [folder_id, trip_id]` (add other trip IDs for places shared across trips), `link`, and a nested `visits` list when visit dates/notes are known. Use `POST /api/visits/` for extra visits to existing locations. Put transcript notes verbatim in visit `notes`.
5. **Lodging, transport, notes, checklists, activities**: `POST /api/lodgings/`, `/api/transportations/`, `/api/notes/`, `/api/checklists/`, `/api/activities/` with `collection: <trip_id>`, filling every field the transcript actually supports. Use `Note` records for anecdotes, quotes, and unresolved references.
6. **Itinerary items**: `POST /api/collections/<trip_id>/itinerary-items/` to place locations/visits, lodging, transport, notes and checklists on `day_index` (1-based) in `order`, with `start_time`/`end_time`/`span_end_index` only when stated. Use `is_global: true` for trip-wide notes, and omit `day_index` for Ideas when the day is unknown.
7. **Photos (optional)**: `POST /api/images/import-from-urls/` with `content_type: "location"`, `object_id: <location_id>`, `urls` (1–2 matching titles from `/api/places/images/`), `source: "wikipedia"`.
8. **Share**: invite Milien as `editor` to the folder and every trip (see Identity and sharing).

Work trip by trip and location by location so you stay within your context window; if a write returns `400 validation_error`, read `detail` and `fields`, fix the payload, and retry once.

## Step 4 — Verify and report

- `GET /api/collections/<id>/` for the folder and each trip to confirm days, locations, visits and other records were saved.
- Summarize for the user: person's name, collections created with IDs, counts of locations/visits/notes/lodging/transport/itinerary items/photos, that Milien was invited as editor (pending acceptance), and a short list of things deliberately **not invented** (missing dates, ambiguous places, failed enrichment lookups).
