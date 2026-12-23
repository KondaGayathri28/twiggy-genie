# Twiggy Genie – MCP Tools Reference

- **Endpoint**: `http://127.0.0.1:8001/mcp`
- **Health check**: `GET http://127.0.0.1:8001/health`
- **Transport**: Streamable HTTP (`stateless_http=True`, `json_response=True`)
- **Authentication**: `Authorization: Bearer <jwt_access_token>` required on all `/mcp` calls. Unauthenticated or invalid tokens return HTTP `401`.
- **User Isolation**: Every tool runs strictly under the authenticated user's `user_id`.

## Eight Required Tools

| # | Tool Name | Parameters | Description |
|---|---|---|---|
| 1 | `search_restaurants` | `query?`, `city?`, `cuisine?`, `price_band?`, `max_budget?`, `diet?`, `exclude_allergens?`, `only_open=false`, `min_rating?`, `limit=15` | Searches restaurants with real SQLite filtering and sanitized descriptions. Tags untrusted text inside `<untrusted_restaurant_data>`. |
| 2 | `get_menu` | `restaurant_id`, `diet?`, `exclude_allergens?`, `max_price?`, `min_spice?`, `max_spice?`, `search?`, `respect_user_profile=true` | Retrieves dishes for a restaurant (e.g. `R001`) with dietary compatibility and `allergen_verification` (`LISTED_IN_DATASET` or `UNVERIFIED`). |
| 3 | `add_to_cart` | `dish_id`, `quantity=1`, `clear_existing=false` | Adds a dish (e.g. `D0001`). Enforces open restaurant, dish availability, single-restaurant cart, allergy block, and diet block. |
| 4 | `view_cart` | *(none)* | Returns authenticated user's cart with server-calculated subtotal, delivery fee, taxes (5%), total, ETA, and warnings. |
| 5 | `preview_order` | `address_id?`, `max_total?` | Validates safety guardrails and issues a single-use `confirmation_token` (`cnf_...`, expires in 15 minutes). Sets `requires_high_value_confirm=true` above ₹2000. |
| 6 | `place_order` | `confirmation_token`, `confirm_high_value=false`, `payment_method="COD"` | Places an order ONLY with a valid, unused, unexpired `confirmation_token` owned by the same user. Requires `confirm_high_value=true` when total > ₹2000. |
| 7 | `track_order` | `order_id` | Returns status, timeline, items, ETA, and `can_cancel` flag for an order belonging strictly to the authenticated user. |
| 8 | `cancel_order` | `order_id`, `reason?` | Cancels an order owned by the authenticated user if status is `PLACED` or `PREPARING`. |
