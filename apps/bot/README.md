# Offline Telegram bot

## Synthetic button navigation

An offline harness supplies `BotNavigation(transport, source)` to
`create_router(navigation=...)`. The transport handles `SendMessage`,
`EditMessageText` and `AnswerCallbackQuery` in memory. The default router
and `parallel-bot --check` continue to register the synthetic `/health`
command independently of the navigation harness.

- With the channel requirement disabled, the first `/start` opens the Russian
  main menu in the synthetic user's private chat regardless of the Telegram
  locale. Once the first message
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

## Offline session capacity

`BotNavigation(..., max_sessions=1024)` accepts a positive integer limit per
harness instance on one event loop. Only a valid private-chat `/start` can
reserve a slot. The check and insertion happen before the first await, so an
in-flight first `/start` already occupies its slot and another `/start` for
the same chat reuses it.

At capacity, `/start` from a new chat returns without a send, edit,
reconciliation lookup or fixture read. Unknown or foreign callbacks retain
their stale acknowledgement behavior and never allocate a session. Existing
sessions keep their confirmed keyboard, saved language, onboarding admission,
pending reads and delivery state, including uncertain attempts and cooldowns.
Existing users can navigate and explicitly recover delivery at capacity.

By default slots are retained for the lifetime of the harness. Offline tests
can opt in with `BotNavigation(..., idle_timeout=30.0)`. The timeout is in
seconds and must be finite and positive. Idle age starts at the latest
accepted `/start` or callback from the confirmed current keyboard. The
optional `idle_clock` supplies monotonic seconds for deterministic tests.

When all slots are occupied, a valid, admitted `/start` for a new private
chat may replace the oldest eligible session at or beyond the idle timeout.
The smaller chat ID breaks an age tie. Each replacement and reservation
occurs before the first await. Only a settled home screen with default
settings and no selection, or a clean failed initial send with no retained
state, can qualify. Sessions with active handlers, locks, unfinished reads
or acknowledgements, unresolved delivery, cooldowns, saved language,
marketing choice or verified membership are retained. Unknown callbacks
never reserve a slot or renew its idle age.

Reclamation retires the old keyboard locally. The returning chat must send
`/start` to receive a new message. Each opted-in session has a distinct
keyboard generation within the harness, even if the transport reuses a
message ID. Retained sessions keep the normal edit-first recovery. Capacity
checks neither mutate old messages nor reconcile delivery, and there is no
background sweep or retired-session history.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/92)

## Offline navigation handler capacity

Each `BotNavigation` instance accepts positive integer limits of 64 admitted
handlers in total (`max_handlers`) and 4 per chat
(`max_handlers_per_session`) by default. Valid private-chat `/start` and
callbacks for an existing owned chat share both limits. The harness reserves
a slot before any session allocation or lock wait. The slot covers the whole
handler, including fixture reads and any resulting edits. Completion, errors
and cancellation release it. Work already started by delivery and fixture
adapters follows its own tracking and recovery rules.

Requests above either limit return immediately without acknowledgement,
session allocation, edits, sends or reads. Admitted callbacks still check the
current message and keyboard under the session lock. Invalid or foreign
callbacks can receive the existing stale reply through the separately capped
acknowledgement path.

BOT2-03 remains open for upstream dispatcher queues and external tasks,
session reclamation, durable state, cross-process reconciliation and live
Telegram behavior.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/101)

## Offline acknowledgement and read capacity

Each `BotNavigation` instance has independent positive integer limits of
32 pending callback acknowledgements (`max_ack_tasks`) and 16 pending
quote, membership, subscription, registered-device, payment-history and trial-status reads combined
(`max_read_tasks`). A task occupies
its slot until it finishes, including when it ignores a cancellation request
after a timeout, caller cancellation or screen change. Late task errors are
collected by the harness.

When acknowledgement capacity is full, navigation skips the acknowledgement
and still checks callback ownership and the active keyboard. When read
capacity is full, the current screen shows the existing localized unavailable
or retry state. A later retry can use a released slot. Late results from
departed or timed-out reads leave the current screen and admission intact.

[Assignment](https://github.com/Dimash313/ParallelVPN/issues/97)

## Synthetic subscription status

**My subscription** shows status, expiry, traffic allowance, used traffic
and remaining traffic in Russian, English or Arabic. The default screen shows
unknown status and dashes for missing facts. An injected
`BotNavigation(..., subscription_source=...)` reads a `SubscriptionSnapshot`
for the owned synthetic chat. The snapshot has an explicit display state and
can include a period, UTC expiry, quota and period-bound usage measurement.
The chat and period IDs are used for validation inside the fixture.

The screen distinguishes confirmed absence of a subscription from unknown
status and an unavailable read. It formats validated counters in IEC units
and derives remaining bytes before rounding. A confirmed zero is shown as
zero. Missing counters stay unknown. Measurement freshness is relative to
the fixture snapshot time, with the observation time shown in UTC. A sample
aged five minutes or more is labeled stale. Contradictory or misbound facts
show the same localized retry screen as a failed or saturated read.

The subscription, quote and membership sources share the same read capacity
and deadlines. Results apply to the current frame after a confirmed loading
message. Configure and Back remain available throughout. The screen displays
synthetic data and confers no access or entitlement. Live Telegram client
rendering remains future acceptance work.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/107)

## Synthetic trial status

**My subscription → Trial subscription** displays a read-only status in RU,
EN or AR. Inject `BotNavigation(..., trial_source=...)` to supply a frozen
`TrialSnapshot` for the owned synthetic chat. The default status is unknown.
Unknown and pending results carry no verification time. An eligible or
ineligible result requires a UTC verification time at or before the fixture's
UTC snapshot time and less than five minutes old at that snapshot. This
window validates synthetic evidence relative to the snapshot.

Subscription absence and successful sign-in leave the trial status unknown
unless the trial source supplies a valid result. An eligible result that
conflicts with the displayed known subscription fails closed. All eligibility
labels are synthetic, and the screen offers only Back and, after a read
failure, Retry. Real trial decisions, terms and activation remain separate.

Trial status uses the existing handler and read limits, confirmed loading
frame, deadline and cancellation guards. Back returns to the subscription
screen. [Assignment](https://github.com/Dimash313/ParallelVPN/issues/125)

## Synthetic registered devices

**My subscription → Registered devices** displays a read-only list in RU,
EN or AR. The existing subscription device-count selector remains in the
Configure flow. Inject `BotNavigation(..., device_source=...)` to supply a
`DeviceSnapshot` for the owned synthetic chat. The result must match the
subscription period when the subscription screen has one. Fixtures with
device facts bind the capacity and inventory to the same period.

The screen numbers devices in list order and displays platform labels from
a closed set. Optional registration and observation dates are shown in UTC.
Fixture IDs stay internal. A missing inventory displays as unknown, a
verified empty tuple displays an empty list, and an aged observation carries
its timestamp and a stale label. Occupied slots include the registered
devices and any verified reservations. Free slots require both known capacity
and known occupancy. Missing values display as dashes and a verified zero
displays as zero. Caps and inventory range from one to ten slots and zero to
ten entries respectively. A snapshot above the cap is unavailable in this
fixture. Reconciliation after a cap reduction remains separate work.

Back returns to **My subscription**. Failed, invalid or saturated reads show
a localized retry. Device reads use the existing handler limits, confirmed
loading frame, shared read capacity, deadlines and cancellation guards. The
fixture displays registrations and slot facts. Live presence, device actions,
access authorization and actual Telegram-client verification are outside
this scope.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/113)

## Synthetic payment history

**My profile → Payment history** lists up to ten read-only synthetic records
in RU, EN or AR. Inject `BotNavigation(..., payment_history_source=...)` to
read a `PaymentHistory` for the owned synthetic chat. Missing records show an
unknown history. A confirmed empty tuple shows an empty history. Records use
the P-PAY customer status labels and show the UTC record date, newest first.
The display order carries no settlement or ledger meaning. Fixture identifiers
stay internal.

Amounts are unknown by default. An explicit `SampleAmount` is labeled in its
row and rendered from exact, nonnegative integer minor units. The synthetic
formatter supports RUB, USD and EUR with exponent 2, and JPY with exponent 0.
This describes display fixtures. Payment processing, refunds and entitlement
decisions remain outside this read-only screen.

Back returns to the profile. Failed, inconsistent or saturated reads offer a
localized retry. History uses the shared handler and read limits, confirmed
loading frame, deadline and cancellation guards.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/120)

## Synthetic notification preferences

**My profile → Notifications** explains required service and security notices
separately from optional marketing. The screen has labeled buttons for both
marketing choices in Russian, English and Arabic. The initial state is unset,
with marketing off by default. The demo choice stays in the owner's private
chat session through navigation, a language change and repeated `/start`.
Subscription management and product offers remain available in every state.
The choice exists only in memory and creates no real consent or dispatch.

Changing the choice first delivers an intermediate frame with no displayed
choice. The session commits the choice only after that frame is confirmed.
If confirmation fails or the callback is cancelled before that point, the
previous choice remains. If the result frame fails after the commit, reopening
Notifications from the profile shows the saved demo choice once delivery
recovers. `/start` uses the normal edit-first recovery for an uncertain frame.
An already selected choice needs only a refresh. Foreign, stale or unconfirmed
keyboards cannot change the setting.

## Offline help

**Help** offers five read-only topics in Russian, English and Arabic.
They explain subscription and renewal status, device registrations and
traffic measurements, connection availability, cancellation and refunds,
and privacy and account deletion. Help describes the difference between
stale, unknown and confirmed data. The support and privacy request channel
is unavailable in this preview. Help contains no contact links, forms or
live connection instructions.

**Back** returns from a topic to the help list, then to the screen that
opened it. Before channel admission this means either the membership screen
or paused onboarding. Returning from Help does not run a membership lookup.
An explicit membership check or a new `/start` retains its normal behavior.
Help uses the current confirmed keyboard and edit-first navigation, with
no fixture reads or support requests.
[Assignment](https://github.com/Dimash313/ParallelVPN/issues/145)

## Official-channel onboarding fixture

The requirement is disabled by default. An offline harness enables it by
injecting `ChannelOnboarding(enabled=True)` and a `MembershipSource` into
`BotNavigation`. `ChannelOnboarding.channel_url` accepts a synthetic HTTPS
link on an `.invalid` domain. `MembershipFixtures` takes synthetic user IDs
and states, and returns `UNKNOWN` for an unlisted user.

With the requirement enabled, `/start` opens the Russian onboarding screen
and checks the fixture. `MEMBER` opens the main menu. The join button displays
the configured fixture URL, and the check button repeats the lookup. Pending,
unknown, unavailable and confirmed non-member results each have their own
message. Help remains available, and Back pauses onboarding until the user
resumes or sends `/start` again.

IDs in `ChannelOnboarding.existing_customers` retain the full navigation,
including subscription management and Help with cancellation and refund
information, without a membership lookup. A verified member can return to the
main menu in the same in-memory session without another lookup. Rechecks
across sessions and after a restart remain a policy decision.

Quote and membership fixture reads have a two-second deadline by default.
Timeouts, source failures, and invalid results show a localized retry state.
Leaving a screen requests cancellation of its read. Only the current frame
can receive a result, even if a fixture returns after cancellation. Quote
values must match the current selection and fit in 80 printable characters
each. Empty values use `None`.

BOT2-02 is addressed for local fixture reads. BOT2-01 is covered by the
offline delivery scenarios below. Live membership and the official channel
configuration require separate approval and checks.
[Offline audit](https://github.com/Dimash313/ParallelVPN/issues/40#issuecomment-7336500880)

## Offline delivery and recovery

`parallel_bot.delivery.NavigationDelivery` takes an injected
`MessageTransport` and a numeric chat ID. It can start without a message or
with the positive ID of an already confirmed message. Call
`await delivery.deliver(text, reply_markup=keyboard)` to send the first frame
or edit the active one. The result contains `sent`, `edited`, `unchanged`
or `replaced` and the confirmed message ID.

| Transport outcome | Delivery behavior |
|---|---|
| Matching edit confirmation or recognized “message is not modified” rejection | Keep the existing ID. |
| Exact “message to edit not found” or “message can't be edited” rejection for this edit | Attempt one replacement in the same chat. Rebind only after a valid confirmation. |
| `SendRejected` for the exact synthetic request | Allow a later explicit attempt. |
| Valid `TelegramRetryAfter` for the exact edit or send | Block new delivery attempts until the monotonic cooldown expires. This also applies when the response arrives after caller timeout or cancellation. |
| Edit times out, is cancelled, or has an unknown result | Invalidate the keyboard. `/start` can edit the same target once the previous call settles. |
| Initial or replacement send times out, is cancelled, or has an unknown result | Block another send and keyboard actions until the injected fake transport can reconcile the original request. |

The harness can pass an asynchronous `reconcile_send` callable to
`BotNavigation`. It looks up the original `SendMessage` in the fake
transport's in-memory records. Return the delivered `Message` for that
exact operation, `SendResolution.NOT_APPLIED` for terminal proof it never
took effect, or `SendResolution.UNKNOWN` when neither is established. An
empty lookup, elapsed time or a callback is insufficient proof. A valid
confirmation matches the chat, message ID constraints, text and keyboard.
After positive reconciliation the next navigation attempt edits that message.
With terminal negative evidence an explicit `/start` can attempt a send.
A late `TelegramRetryAfter` tied to the original send is itself evidence of
rejection when it gives a positive integer delay. The cooldown begins when
the transport reports the rejection. Until it expires, neither reconciliation
nor another edit or send runs. Without valid terminal evidence an uncertain
send stays blocked. An uncertain keyboard stays invalid until a new frame is
confirmed.

Each operation has a two-second wait by default. An update attempts at most
one reconciliation read, one edit and one send per delivery, with no
automatic resend. The session serializes updates and waits for suspended
sends or edits to settle before making further delivery changes. Callback
acknowledgement has its own bounded attempt. A failed acknowledgement leaves
ownership and keyboard validation in effect. Navigation handles transport
errors without logging raw details. Caller cancellation still propagates.

The fake transport can simulate an applied operation whose response was lost.
The tests exercise both this case and requests that never took effect. State
and reconciliation are limited to one event loop and in-memory session.
Cross-process deduplication, live Telegram delivery and client behavior
remain outside the verified scope.
