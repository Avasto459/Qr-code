# Dastarkhon V5 — QR menu redesign

## Updated files
- `static/app.css`: premium responsive QR-menu styles, corrected sticky header/category offsets, category label spacing and stacking order, dish card/photo presentation, button/cart micro-interactions, reduced-motion handling.

## Preserved
- React components and API requests were not changed.
- QR routes (`/menu/...`), search, category filtering, language selector, cart persistence, idempotency key, and order submission logic remain unchanged.
- Existing uploaded dish photos and static fallback images remain in use.

## Build
Run the existing `./start.sh`; it builds the frontend from `frontend/src` and starts the Flask application. No database migration is required.
