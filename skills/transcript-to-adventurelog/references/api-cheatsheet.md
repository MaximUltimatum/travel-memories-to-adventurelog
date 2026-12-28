# AdventureLog API cheat sheet (v0.14.0)

Source of truth: `GET /api/schema/` (OpenAPI JSON; Swagger UI at `/api/docs/`, ReDoc at `/api/docs/redoc/`).
Use `scripts/al_api.py` for all calls. Every path ends with `/`. Errors are JSON:
`{"detail": "...", "code": "...", "fields": {"field": ["..."]}}` on `400 validation_error`.
List endpoints are paged `{"count", "next", "previous", "results"}` (`page_size` max 1000); use `--all` to follow `next`.
Nested child lists (days, itinerary items) are plain arrays.

## Auth and account
- `GET /api/account/` — verify the key and identify whose account it is (`user.uuid`, `username`, `first_name`, `last_name`).
- `GET /api/users/<username>/` — resolve another user's `user.uuid`; use `share_username` / `share_user_uuid` from `config.sample.json` (`al_api.py --print-config`) for the configured sharing target.
- Header: `X-API-Key: al_...` (handled by the helper). Never put the key in skill files, notes, or prompts.

## Collections
- `GET /api/collections/?page_size=1000` — existing collections to avoid duplicates.
- `POST /api/collections/` — `{"name": "...", "type": "folder" | "trip", "description": "...", "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD", "day_count": N, "timezone": "Europe/Rome", "visibility": "private"}`.
  Only `name` is required. `type: "trip"` (or dates) gives a day plan; send `day_count` or `end_date` to set its length.
  Collections cannot nest: a `folder` groups locations, a `trip` has numbered days/itinerary.
- `GET /api/collections/<id>/` — full collection with `locations`, `itinerary_days`, `itinerary`, `lodging`, `transportations`, `notes`, `checklists`.
- `PATCH /api/collections/<id>/` — update fields.
- `GET /api/collections/<id>/sharing/` — members, pending invites, guest links.
- `POST /api/collections/<id>/invites/` — `{"user": "<uuid>", "role": "editor"}` (or `viewer`). Invites are pending until the recipient accepts.
- `GET /api/collections/<cid>/days/` — list days (`id`, `index`, `date`, `name`, `description`).
- `POST /api/collections/<cid>/days/` — `{"position": N, "name": "...", "description": "..."}` to insert a day (returns `PlanStateWithDay` with `day` UUID).
- `PATCH /api/collections/<cid>/days/<day_id>/` — `{"name": "...", "description": "..."}` (does not change dates).
- `POST /api/collections/<cid>/itinerary-items/` — `{"content_type": "location"|"visit"|"lodging"|"transportation"|"note"|"checklist", "object_id": "<uuid>", "day_index": 1, "order": 0, "start_time": "09:00", "end_time": "11:00", "timezone": "Europe/Rome", "span_end_index": 3, "is_global": false, "is_optional": false}`.
  Omit `day_index` for Ideas; `is_global: true` for trip-wide. A `visit` places its location. Placing never creates a visit.
  Use `GET /api/collections/<cid>/itinerary/auto-generate/` only on date-keyed trips (fails `400 day_based` on day-based ones).

## Places / enrichment (requires auth)
- `GET /api/places/search/?q=<name>` — `{"count", "results": [...]}` with `name`, `display_name` (address), `lat`, `lon`, `place_id`, `category`, `types`, `website`, `google_maps_url`, `photos` (server proxy URLs), `provider` (`google`/`osm`). Always check `display_name`/`addresstype` to disambiguate same-named places.
- `GET /api/places/details/?place_id=<id>` (or `&name=`) — `formatted_address`, `description`, `website`, `phone_number`, `types`, `rating`.
- `GET /api/places/description/?name=<name>&lang=en` — Wikipedia `title`, `extract` (plain text). `&source=google` uses Google summaries.
- `GET /api/places/images/?name=<name>` — `{"images": [{"source": "<url>", "title", "width", "height", "type"}]}` (up to 8, Wikipedia).
- `POST /api/images/import-from-urls/` — `{"content_type": "location", "object_id": "<uuid>", "urls": ["..."], "source": "wikipedia"}` (max 10 URLs; returns `created`, `results`).
- `GET /api/categories/` — existing location categories (name/display_name/icon), e.g. `general`, `city`, `landmark`, `food`, `parks`, `trailhead`.
- `GET /api/countries/`, `GET /api/regions/?country=XX`, `GET /api/regions/<id>/cities/` — geographic reference.
- `webfetch` can supplement with Wikipedia or official sites when the API returns no usable data.

## Locations and visits
- `GET /api/locations/?page_size=1000` — existing locations (light form).
- `POST /api/locations/check-duplicates/` — `{"name": "...", "latitude": ..., "longitude": ..., "location": "..."}` → `{"matches": [{"id", "name", "score", "distance_meters", ...}]}`.
- `POST /api/locations/`:
  ```json
  {
    "name": "St. Mark's Basilica",
    "description": "Wikipedia: ...",
    "location": "San Marco, 30100 Venezia VE, Italy",
    "latitude": 45.4342,
    "longitude": 12.3388,
    "category": {"name": "landmark"},
    "collections": ["<folder-uuid>", "<trip-uuid>"],
    "tags": ["church", "Venice"],
    "link": "https://...",
    "visits": [{"start_date": "1974-06-12T09:00:00+01:00", "end_date": "1974-06-12T11:00:00+01:00", "timezone": "Europe/Rome", "notes": "..."}]
  }
  ```
  Only `name` required. Nested `visits` are atomic with the location (omit `id` and `location` in nested visits).
  `city`, `country`, `region` are derived server-side from coordinates. `timezone` must be an IANA name from `TimezoneEnum`.
- `POST /api/visits/` — `{"location": "<uuid>", "start_date": "...", "end_date": "...", "timezone": "...", "notes": "..."}` for an existing location.
- `POST /api/locations/quick-add/` — alternative one-call creation from a `/api/places/search/` result (`name`, `latitude`, `longitude`, `location`, `description`, `category`, `collection`, `photos`); auto-geocodes and imports photos, but accepts only one collection.

## Other trip records (all accept `collection: "<trip-uuid>"`)
- `POST /api/notes/` — `{"name", "content", "date": "YYYY-MM-DD", "collection": "..."}` (`is_private`, `links` optional).
- `POST /api/lodgings/` — `{"name", "type": "hotel"|"hostel"|"resort"|"bnb"|"campground"|"cabin"|"apartment"|"house"|"villa"|"motel"|"other", "description", "location", "latitude", "longitude", "check_in", "check_out", "timezone", "reservation_number", "price", "collection"}`.
- `POST /api/transportations/` — `{"name", "type": "car"|"motorcycle"|"plane"|"train"|"bus"|"boat"|"bike"|"walking"|"other", "from_location", "to_location", "start_code", "end_code", "flight_number", "date", "end_date", "start_timezone", "end_timezone", "description", "collection"}`.
- `POST /api/checklists/` — `{"name", "items": [{"name": "...", "is_checked": false}], "date", "collection"}` (send full `items` list on update).
- `POST /api/activities/` — `{"name", "sport_type": "Walk"|"Hike"|"Swim"|"Ride"|..., "start_date", "timezone", "distance", "visit"|"day"|"collection", "description" not supported; only include when the transcript gives concrete details}`.

## Useful conventions
- Dates/times: ISO 8601 (`1974-07-15`, `1974-07-15T10:30:00+01:00`). Only write a date when the transcript states or strictly entails it.
- `day_count` without `start_date`/`end_date` is allowed: lets you build a day-by-day plan for an undated trip.
- `CollectionVisibilityEnum`: `private`, `signed_in`, `unlisted`, `public`. Default to `private` for someone else's personal memories.
- Status codes: `400 validation_error`, `401 not_authenticated`/`authentication_failed`, `403 permission_denied`, `404 not_found`, `409 conflict`, `429 throttled`.
