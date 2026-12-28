---
name: Transcript to AdventureLog
description: Turn a conversation transcript about someone's travels into a rich archival set of AdventureLog collections, trips, day plans, locations, visits, notes and photos on an AdventureLog instance
---

# Transcript to AdventureLog

Archive someone's journeys in AdventureLog so they can be retraced someday. Read the transcript, fill in every field you reasonably can. Use `scripts/al_api.py` (relative to this skill's base directory) for all calls — it sets `X-API-Key`, handles `--all` pagination, reads non-secret defaults from `config.sample.json` (overridable with a local `config.json`), and keeps the key out of shell history. Run `al_api.py --print-config` to see the configured server origin and sharing target. `references/api-cheatsheet.md` has exact payloads and enums; do not load `/api/schema/` (it is huge).

## Start (ask before writing)

1. **Transcript file path** — read the entire file.
2. **API key** for that person's account — prefer `~/.secrets/adventurelog-<person-slug>-api-key` (`chmod 600`) or `ADVENTURELOG_API_KEY`. If pasted in chat, save it there immediately with `chmod 600`; never echo it or put it in notes or skill files.

Skip anything already supplied.

## Account & sharing

`python3 <skill-dir>/scripts/al_api.py --key-file ~/.secrets/adventurelog-<person-slug>-api-key GET /api/account/` — verify the key works. Take `share_username`, `share_user_uuid` and `share_role` from `config.sample.json` (or `al_api.py --print-config`), resolving the UUID via `GET /api/users/<share_username>/` with `share_user_uuid` as fallback. **Share every collection with that configured user as `share_role`**: check `GET /api/collections/<id>/sharing/`, then `POST /api/collections/<id>/invites/` with `{"user": "<uuid>", "role": "<share_role>"}` for the folder and every trip. Invites stay pending until accepted — report that. Skip if already signed in as the configured user.

## Archival rule: fill gaps, don't sweat precision

This is for keepsakes, not legal records. When a date, duration, day order or time is approximate ("summer of '74", "a couple of weeks", "a few days in Rome"), **pick a plausible concrete value and record it as gospel** — if it's wrong, it's wrong. Turn vague spans into `start_date`/`end_date`, `day_count`, day numbers and visit dates; place stops on days in the order the story implies; give trips a tidy title even if none was spoken. Still don't invent named people, hotels, flights, prices or quotes that were never mentioned, and never present web-sourced facts as the speaker's memories: prefix Wikipedia text with `Wikipedia: ...` and keep anecdotes/quotes verbatim in `Note.content` and visit `notes`. Do not delete or overwrite existing records without asking.

## Workflow

1. **Map the transcript** — list journeys, every named place (cities, landmarks, hotels, stations, restaurants), visits, stays, transport, activities, anecdotes and to-dos. Check `al_api.py --all GET /api/collections/?page_size=1000` and `al_api.py --all GET /api/locations/?page_size=1000` to reuse rather than duplicate.
2. **Enrich places** — `GET /api/places/search/?q=<name>` for coords, address, category and links (disambiguate with `display_name`), `GET /api/places/details/?place_id=...`, `GET /api/places/description/?name=...` (1–3 Wikipedia sentences → `Wikipedia: ...`), `GET /api/places/images/?name=...` for photos; use `webfetch` on Wikipedia or official pages if the API lacks an objective fact (e.g. an IANA timezone). Match `category` to `GET /api/categories/`.
3. **Create in dependency order** — write request bodies to `/tmp/opencode/*.json` and pass `--data-file` to avoid quoting issues:
   - `POST /api/collections/` folder `{"name": "Travels", "type": "folder", ...}` — gathers all places (collections can't nest).
   - `POST /api/collections/` one `{"name": "<Trip Title>", "type": "trip", ...}` per journey with dates/day_count/timezone.
   - `GET /api/collections/<trip_id>/`, then `POST /api/collections/<cid>/days/` or `PATCH /api/collections/<cid>/days/<day_id>/` for day names/descriptions.
   - `POST /api/locations/check-duplicates/` first; reuse a confident match or `POST /api/locations/` with coords, address, `category`, `collections: [folder_id, trip_id]`, `link` and nested `visits` (transcript notes verbatim). Extra visits via `POST /api/visits/`.
   - `POST /api/lodgings/`, `/api/transportations/`, `/api/notes/`, `/api/checklists/`, `/api/activities/` with `collection: <trip_id>`; notes hold quotes/anecdotes.
   - `POST /api/collections/<cid>/itinerary-items/` to place stops, stays, journeys, notes and checklists on `day_index` in `order`, with times/`span_end_index` when known and `is_global: true` for trip-wide items.
   - `POST /api/images/import-from-urls/` with 1–2 well-titled Wikipedia photos on major locations.
   - Invite the configured sharing user (with `share_role`) to the folder and every trip.
   Work trip by trip; on `400 validation_error`, fix `fields` and retry once.
4. **Verify & report** — `GET /api/collections/<id>/` for each collection; report collection IDs, record counts, pending invites for the configured sharing user, and the approximate details you filled in so the user knows what might need correcting.
