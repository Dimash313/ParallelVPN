# Offline Telegram bot

## Synthetic button navigation

An offline harness supplies `BotNavigation(transport, source)` to
`create_router(navigation=...)`. The transport handles `SendMessage`,
`EditMessageText` and `AnswerCallbackQuery` in memory. The default router
and `parallel-bot --check` continue to register the synthetic `/health`
command independently of the navigation harness.

- The first `/start` opens the Russian main menu in the synthetic user's
  private chat regardless of the Telegram locale. Once the first message
  is confirmed, subsequent actions edit its text and inline keyboard.
  Menu buttons open the subscription, profile, referral, help and
  connection-status screens.
- The subscription flow offers 30, 90, 180 and 360 days and two rows of five
  device buttons. The summary, back and change buttons keep the current
  selection in memory. Profile data and the `.invalid` referral link are
  fixtures. The connection screen displays demo availability only.
- The default quote source marks price and traffic as unconfigured (`Не настроено` in Russian).
  An injected asynchronous source can supply display values for the exact
  selection. `FixtureSource(sample_quote=True)` enables a labeled sample
  for 90 days and 3 devices. Unavailable or mismatched responses can be
  retried. A result for a departed screen is discarded.
- **My profile → Interface language** offers Русский, English and العربية.
  Choosing a language immediately opens the localized profile. The
  preference stays in the in-memory session through navigation and repeated
  `/start`. Persistence across restarts requires future approved backend
  integration.
- The harness checks callback ownership against the private chat, the
  current confirmed message and the displayed keyboard. Back, repeated
  `/start`, and successful navigation invalidate the previous keyboard.

Run the fake-transport and dispatcher scenarios from the repository root
after `make bootstrap`.

```sh
uv run --no-sync pytest tests/test_bot.py tests/test_bot_delivery.py tests/test_bot_navigation.py
```

## Edit-first delivery

`parallel_bot.delivery.NavigationDelivery` takes an injected
`MessageTransport` and the numeric chat ID and positive message ID of a
confirmed navigation message in a regular chat. Call
`await delivery.deliver(text, reply_markup=keyboard)` to edit plain text and
an optional inline keyboard. The result contains `edited`, `unchanged` or
`replaced` and the confirmed message ID. The transport executes each supplied
aiogram method at most once and propagates its original exception with the
same method object.

| Transport outcome | Delivery behavior |
|---|---|
| Confirmed edit or recognized “message is not modified” rejection | Return the existing ID. |
| `TelegramBadRequest` with exactly “Bad Request: message to edit not found” or “Bad Request: message can't be edited” for this edit | Attempt one replacement in the same chat. Keep its ID only after validating the response. |
| Valid `TelegramRetryAfter` for this edit or send | Raise `DeliveryRateLimited` with the delay. The same instance rejects early calls with the remaining whole seconds. The caller decides when to retry. |
| Timeout, network failure, unknown or malformed edit error | Propagate the failure without sending. A malformed success response raises `DeliveryUnconfirmed`. |
| Replacement fails, is cancelled, or returns an invalid confirmation | Propagate the original error or `DeliveryUnconfirmed`. Further calls raise `ReplacementUnresolved` until the caller independently confirms the current message and creates a new instance with its ID. |

Reuse one instance per navigation message and event loop. It serializes concurrent updates, so a waiting call edits a confirmed replacement rather than sending another. This memory-only primitive does not deduplicate across instances or process restarts. Persisting or reconciling navigation IDs belongs to the future caller. The adapter does not log. Keep raw transport exceptions out of logs because they may contain request details.

The offline harness handles the initial send. An uncertain initial send
also blocks another send within the same in-memory session. Live Telegram,
payments, entitlements and VPN service are outside this prototype's scope.
