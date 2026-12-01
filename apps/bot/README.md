# Offline Telegram message delivery

`parallel_bot.delivery.NavigationDelivery` takes an injected `MessageTransport` and the numeric chat ID and positive message ID of a confirmed navigation message in a regular chat. Call `await delivery.deliver(text)` to update it with plain text. The result contains `edited`, `unchanged` or `replaced` and the confirmed message ID. The transport must execute each supplied aiogram method at most once and propagate its original exception with the same method object. Tests use a fake transport that records these requests.

| Transport outcome | Delivery behavior |
|---|---|
| Confirmed edit or recognized “message is not modified” rejection | Return the existing ID. |
| `TelegramBadRequest` with exactly “Bad Request: message to edit not found” or “Bad Request: message can't be edited” for this edit | Attempt one replacement in the same chat. Keep its ID only after validating the response. |
| Valid `TelegramRetryAfter` for this edit or send | Raise `DeliveryRateLimited` with the delay. The same instance rejects early calls with the remaining whole seconds. The caller decides when to retry. |
| Timeout, network failure, unknown or malformed edit error | Propagate the failure without sending. A malformed success response raises `DeliveryUnconfirmed`. |
| Replacement fails, is cancelled, or returns an invalid confirmation | Propagate the original error or `DeliveryUnconfirmed`. Further calls raise `ReplacementUnresolved` until the caller independently confirms the current message and creates a new instance with its ID. |

Reuse one instance per navigation message and event loop. It serializes concurrent updates, so a waiting call edits a confirmed replacement rather than sending another. This memory-only primitive does not deduplicate across instances or process restarts. Persisting or reconciling navigation IDs belongs to the future caller. The adapter does not log. Keep raw transport exceptions out of logs because they may contain request details.

This foundation covers an existing ordinary chat message. Initial sends, forum topics, inline or business messages and production transport wiring are outside its interface. The `/health` handler keeps its existing reply behavior. Run the fake-transport tests and health regression from the repository root after `make bootstrap`.

```sh
uv run --no-sync pytest tests/test_bot_delivery.py tests/test_bot.py
```
