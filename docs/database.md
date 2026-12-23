# Twiggy Genie – Database Schema & Dataset Report

## Original Competition Dataset

- **Source directory**: `../1797832421911-twiggy_genie_v1/twiggy_genie_v1/` (preserved untouched, never overwritten).
- **Files discovered**:
  - `restaurants.json` (35,463 bytes, 120 rows) / `restaurants.csv` (16,460 bytes, 120 rows)
  - `dishes.json` (720,446 bytes, 3,000 rows) / `dishes.csv` (191,365 bytes, 3,000 rows)
  - `intents.json` (8,788 bytes, 40 sample evaluation intents)
  - `README.md` (1,438 bytes)
- **Cities (20 restaurants each)**: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune.
- **Cuisines**: South Indian (18), Chinese (15), Street Food (15), Healthy (15), North Indian (15), Seafood (15), Biryani (14), Desserts (13).
- **Open vs Closed**: 111 open, 9 closed (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`).
- **Missing values**: 0 missing values across all columns in both `restaurants.json` and `dishes.json`.
- **Orphan dishes**: 0 (`dishes.restaurant_id -> restaurants.id` integrity verified).
- **Dietary distribution**: `veg` (2,032), `nonveg` (775), `egg` (193); `jain_friendly=true` (768).
- **Allergens**: `dairy` (860), `gluten` (732), `soy` (375), `peanut` (372), `tree_nut` (348), `egg` (255), `shellfish` (191); **875 dishes have empty allergen lists** (flagged as `UNVERIFIED` by guardrails).
- **Flagged untrusted descriptions (8)**: `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`.
- Full machine-readable report generated at `data/dataset_report.json`.

## SQLite Tables (`data/twiggy_genie.db`)

| Table | Purpose | Key Columns |
|---|---|---|
| `users` | Registered users & preferences | `id`, `email` (unique), `password_hash`, `diet_preference`, `allergies_json`, `budget_limit`, `default_city`, `default_address_id` |
| `addresses` | User delivery addresses | `id`, `user_id` (FK), `label`, `street_address`, `city`, `lat`, `lng`, `is_default` |
| `restaurants` | Original 120 competition restaurants | `id` (`R001`–`R120`), `name`, `city`, `cuisine`, `description` (raw preserved), `has_injection_warning`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band` |
| `dishes` | Original 3,000 competition dishes | `id` (`D0001`–`D3000`), `restaurant_id` (FK), `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens_json`, `allergen_info_present`, `price`, `prep_minutes`, `rating`, `is_available` |
| `cart_items` | Per-user shopping cart | `id`, `user_id` (FK), `dish_id` (FK), `restaurant_id` (FK), `quantity`, `unit_price` |
| `order_previews` | Single-use confirmation tokens | `id` (`cnf_...`), `user_id` (FK), `restaurant_id`, `items_snapshot_json`, `subtotal`, `delivery_fee`, `taxes`, `total`, `eta_minutes`, `requires_high_value_confirm`, `status`, `expires_at` |
| `orders` | Placed orders & status timeline | `id` (`ORD-...`), `user_id` (FK), `restaurant_id`, `items_json`, `total`, `eta_minutes`, `status`, `status_history_json`, `confirmation_token`, `payment_method` |
| `chat_sessions` | Multi-turn Genie AI conversations | `id`, `user_id` (FK), `title`, `created_at`, `updated_at` |
| `chat_messages` | Messages & MCP tool call logs | `id`, `session_id` (FK), `user_id` (FK), `role`, `content`, `tool_calls_json` |
| `audit_logs` | Security & commerce audit trail | `id`, `user_id`, `event_type`, `details_json`, `created_at` |

## Repeatable Import

Run `python backend/app/scripts/import_dataset.py` (idempotent; skips if already imported). Pass `--force` to refresh from source files.
