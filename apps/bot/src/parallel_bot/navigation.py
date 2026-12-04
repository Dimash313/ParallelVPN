"""In-memory private-chat navigation for an injected offline transport."""

from asyncio import Lock, Task, create_task, wait
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field, replace
from functools import partial
from math import inf, isfinite
from time import monotonic
from typing import Protocol

from aiogram.methods import AnswerCallbackQuery
from aiogram.types import CallbackQuery, Message

from parallel_bot.copy import COPY, DEFAULT_LANGUAGE
from parallel_bot.delivery import (
    DEFAULT_TRANSPORT_TIMEOUT,
    MessageTransport,
    NavigationDelivery,
    SendReconciler,
    await_transport,
)
from parallel_bot.fixtures import FixtureSource, Quote, QuoteSource, valid_quote
from parallel_bot.onboarding import (
    ChannelOnboarding,
    Membership,
    MembershipFixtures,
    MembershipSource,
)
from parallel_bot.payment_history import PaymentHistory, PaymentHistorySource, valid_payment_history
from parallel_bot.registered_devices import DeviceSnapshot, DeviceSource, valid_devices
from parallel_bot.screens import Frame, MarketingPreference, Screen, View, render
from parallel_bot.subscription import SubscriptionSnapshot, SubscriptionSource, valid_subscription
from parallel_bot.trial import TrialSnapshot, TrialSource, TrialStatus, valid_trial

DEFAULT_MAX_SESSIONS = 1024
DEFAULT_MAX_ACK_TASKS = 32
DEFAULT_MAX_READ_TASKS = 16
DEFAULT_MAX_HANDLERS = 64
DEFAULT_MAX_HANDLERS_PER_SESSION = 4
# Keep the keyboard generation within a fixed number of callback bytes.
_MAX_SESSION_GENERATION = (1 << 64) - 1

type FixtureResult = (
    Quote | Membership | SubscriptionSnapshot | DeviceSnapshot | PaymentHistory | TrialSnapshot
)


class NavigationTransport(MessageTransport, Protocol):
    async def answer(self, request: AnswerCallbackQuery, /) -> None: ...


@dataclass(slots=True)
class Session:
    generation: int | None = None
    last_activity: float | None = None
    lock: Lock = field(default_factory=Lock)
    language: str = DEFAULT_LANGUAGE
    delivery: NavigationDelivery | None = None
    message_id: int | None = None
    frame: Frame | None = None
    admitted: bool = False
    read: Task[FixtureResult] | None = None
    # Includes work that outlives its awaiting handler or frame.
    pending_work: int = 0
    marketing_preference: MarketingPreference = MarketingPreference.UNSET


def _owns_chat(message: Message, user_id: int) -> bool:
    return message.chat.type == "private" and message.chat.id == user_id and user_id > 0


class _TaskCapacity[T]:
    """Own unfinished tasks on one event loop, even after their waiters leave."""

    def __init__(self, capacity: int, setting: str) -> None:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError(f"{setting} must be a positive integer")
        self._capacity = capacity
        self._tasks: dict[object, Task[T] | None] = {}

    def start(
        self, operation: Callable[[], Coroutine[object, object, T]], *, owner: Session | None
    ) -> Task[T] | None:
        if len(self._tasks) >= self._capacity:
            return None
        coroutine = operation()
        slot = object()
        self._tasks[slot] = None
        if owner is not None:
            owner.pending_work += 1
        try:
            task = create_task(coroutine)
        except BaseException:
            coroutine.close()
            self._release(slot, owner)
            raise
        self._tasks[slot] = task
        task.add_done_callback(partial(self._finish, slot, owner))
        return task

    def _release(self, slot: object, owner: Session | None) -> None:
        del self._tasks[slot]
        if owner is not None:
            owner.pending_work -= 1

    def _finish(self, slot: object, owner: Session | None, task: Task[T]) -> None:
        self._release(slot, owner)
        if not task.cancelled():
            task.exception()


class BotNavigation:
    """Keep private-chat navigation state on one offline event loop."""

    def __init__(
        self,
        transport: NavigationTransport,
        source: QuoteSource | None = None,
        *,
        onboarding: ChannelOnboarding | None = None,
        membership_source: MembershipSource | None = None,
        subscription_source: SubscriptionSource | None = None,
        device_source: DeviceSource | None = None,
        payment_history_source: PaymentHistorySource | None = None,
        trial_source: TrialSource | None = None,
        read_timeout: float = 2.0,
        reconcile_send: SendReconciler | None = None,
        transport_timeout: float = DEFAULT_TRANSPORT_TIMEOUT,
        max_sessions: int = DEFAULT_MAX_SESSIONS,
        max_ack_tasks: int = DEFAULT_MAX_ACK_TASKS,
        max_read_tasks: int = DEFAULT_MAX_READ_TASKS,
        max_handlers: int = DEFAULT_MAX_HANDLERS,
        max_handlers_per_session: int = DEFAULT_MAX_HANDLERS_PER_SESSION,
        idle_timeout: float | None = None,
        idle_clock: Callable[[], float] = monotonic,
    ) -> None:
        if not isfinite(read_timeout) or read_timeout <= 0:
            raise ValueError("Fixture read timeout must be finite and positive")
        if not isfinite(transport_timeout) or transport_timeout <= 0:
            raise ValueError("Transport timeout must be finite and positive")
        if type(max_sessions) is not int or max_sessions <= 0:
            raise ValueError("Session capacity must be a positive integer")
        if type(max_handlers) is not int or max_handlers <= 0:
            raise ValueError("max_handlers must be a positive integer")
        if type(max_handlers_per_session) is not int or max_handlers_per_session <= 0:
            raise ValueError("max_handlers_per_session must be a positive integer")
        if idle_timeout is not None and (
            type(idle_timeout) not in (int, float) or not 0 < idle_timeout < inf
        ):
            raise ValueError("Session idle timeout must be finite and positive")
        self._transport = transport
        self._source = source if source is not None else FixtureSource()
        self._onboarding = onboarding if onboarding is not None else ChannelOnboarding()
        self._membership = (
            membership_source if membership_source is not None else MembershipFixtures()
        )
        self._subscriptions = subscription_source
        self._devices = device_source
        self._payments = payment_history_source
        self._trial = trial_source
        self._read_timeout = read_timeout
        self._reconcile_send = reconcile_send
        self._transport_timeout = transport_timeout
        self._max_sessions = max_sessions
        self._idle_timeout = idle_timeout
        self._idle_clock = idle_clock
        self._session_generation = 0
        self._sessions: dict[int, Session] = {}
        self._acks = _TaskCapacity[None](max_ack_tasks, "max_ack_tasks")
        self._reads = _TaskCapacity[FixtureResult](max_read_tasks, "max_read_tasks")
        self._max_handlers = max_handlers
        self._max_handlers_per_session = max_handlers_per_session
        self._active_handlers = 0
        self._handlers_by_chat: dict[int, int] = {}

    def _admit_handler(self, chat_id: int) -> bool:
        # Check and reserve together before the handler's first await.
        active = self._handlers_by_chat.get(chat_id, 0)
        if self._active_handlers >= self._max_handlers or active >= self._max_handlers_per_session:
            return False
        self._active_handlers += 1
        self._handlers_by_chat[chat_id] = active + 1
        return True

    def _release_handler(self, chat_id: int) -> None:
        self._active_handlers -= 1
        remaining = self._handlers_by_chat[chat_id] - 1
        if remaining > 0:
            self._handlers_by_chat[chat_id] = remaining
        else:
            del self._handlers_by_chat[chat_id]

    def _record_activity(self, session: Session) -> None:
        if self._idle_timeout is not None:
            session.last_activity = self._idle_clock()

    def _can_reclaim(self, chat_id: int, session: Session) -> bool:
        if (
            chat_id in self._handlers_by_chat
            or session.lock.locked()
            or session.pending_work
            or session.read is not None
            or session.admitted
            or session.language != DEFAULT_LANGUAGE
            or session.marketing_preference is not MarketingPreference.UNSET
            or session.delivery is None
            or not session.delivery.settled
        ):
            return False
        if session.frame is None:
            return session.message_id is None
        return session.frame.pristine_home and session.message_id is not None

    def _reclaim_idle_session(self) -> bool:
        timeout = self._idle_timeout
        if timeout is None:
            return False
        now = self._idle_clock()
        oldest: tuple[float, int] | None = None
        for chat_id, session in self._sessions.items():
            activity = session.last_activity
            if activity is None:
                continue
            elapsed = now - activity
            if not isfinite(elapsed) or elapsed < timeout:
                continue
            if self._can_reclaim(chat_id, session):
                candidate = (activity, chat_id)
                if oldest is None or candidate < oldest:
                    oldest = candidate
        if oldest is None:
            return False
        del self._sessions[oldest[1]]
        return True

    async def start(self, message: Message) -> None:
        user = message.from_user
        if user is None or user.is_bot or not _owns_chat(message, user.id):
            return
        chat_id = message.chat.id
        if not self._admit_handler(chat_id):
            return
        try:
            await self._start_session(chat_id)
        finally:
            self._release_handler(chat_id)

    async def _start_session(self, chat_id: int) -> None:
        session = self._sessions.get(chat_id)
        if session is None:
            # Check and reserve before awaiting within this event loop.
            if self._session_generation == _MAX_SESSION_GENERATION:
                return
            if len(self._sessions) >= self._max_sessions and not self._reclaim_idle_session():
                return
            generation = None
            if self._idle_timeout is not None:
                self._session_generation += 1
                generation = self._session_generation
            session = Session(generation=generation)
            self._sessions[chat_id] = session
        async with session.lock:
            self._record_activity(session)
            gated = (
                self._onboarding.enabled
                and not session.admitted
                and chat_id not in self._onboarding.existing_customers
            )
            view = View(Screen.MEMBERSHIP if gated else Screen.HOME)
            frame = self._render(session, view)
            if session.delivery is None:
                session.delivery = NavigationDelivery(
                    self._transport,
                    chat_id=chat_id,
                    reconcile_send=self._reconcile_send,
                    transport_timeout=self._transport_timeout,
                )
            if not await self._show(session, frame):
                return
        if gated:
            await self._resolve(session, view, frame, chat_id)

    async def callback(self, query: CallbackQuery) -> None:
        message = query.message
        user = query.from_user
        session = self._sessions.get(user.id)
        if (
            user.is_bot
            or not isinstance(message, Message)
            or not _owns_chat(message, user.id)
            or session is None
        ):
            await self._answer(query, COPY[DEFAULT_LANGUAGE]["stale"])
            return
        if not self._admit_handler(user.id):
            return
        try:
            await self._handle_callback(query, message, session)
        finally:
            self._release_handler(user.id)

    async def _handle_callback(
        self, query: CallbackQuery, message: Message, session: Session
    ) -> None:
        async with session.lock:
            frame = session.frame
            view = (
                frame.choices.get(query.data or "")
                if frame is not None and message.message_id == session.message_id
                else None
            )
            if view is None:
                await self._answer(query, COPY[session.language]["stale"], owner=session)
                return
            self._record_activity(session)
            await self._answer(query, owner=session)
            language = view.language_override or session.language
            if view.screen == Screen.NOTIFICATIONS:
                await self._show_notifications(session, view)
                return
            if (
                (view.screen == Screen.SUBSCRIPTION and self._subscriptions is not None)
                or (view.screen == Screen.REGISTERED_DEVICES and self._devices is not None)
                or (view.screen == Screen.PAYMENT_HISTORY and self._payments is not None)
                or (view.screen == Screen.TRIAL and self._trial is not None)
            ):
                view = replace(view, loading=True)
            next_frame = self._render(session, view, language=language)
            if not await self._show(session, next_frame):
                return
            session.language = language
        if (
            view.screen == Screen.SUMMARY
            or view.loading
            or (view.screen == Screen.MEMBERSHIP and view.membership is None)
        ):
            await self._resolve(session, view, next_frame, message.chat.id)

    async def _show_notifications(self, session: Session, view: View) -> None:
        choice = view.marketing_choice
        if choice is not None and choice is not session.marketing_preference:
            # An edit can become visible even if its confirmation is lost. Show no
            # choice in the intermediate frame until its delivery is confirmed.
            pending = self._render(session, replace(view, loading=True))
            if not await self._show(session, pending):
                return
            session.marketing_preference = choice
        current = replace(view, marketing_preference=session.marketing_preference)
        await self._show(session, self._render(session, current))

    async def _answer(
        self, query: CallbackQuery, text: str | None = None, *, owner: Session | None = None
    ) -> None:
        request = AnswerCallbackQuery(callback_query_id=query.id, text=text)
        try:
            task = self._acks.start(lambda: self._transport.answer(request), owner=owner)
            if task is not None:
                await await_transport(task, self._transport_timeout)
        except Exception:
            # The acknowledgement does not determine whether navigation is authorized.
            return

    def _render(self, session: Session, view: View, *, language: str | None = None) -> Frame:
        language = language or session.language
        channel_url = self._onboarding.channel_url
        if session.generation is None:
            return render(view, language, channel_url=channel_url)
        return render(
            view, language, channel_url=channel_url, session_generation=session.generation
        )

    async def _show(self, session: Session, frame: Frame) -> bool:
        assert session.delivery is not None
        try:
            result = await session.delivery.deliver(frame.text, reply_markup=frame.keyboard)
        except Exception:
            # Transport errors can contain request details. No retry or fallback is issued here.
            return False
        finally:
            if session.delivery.frame_uncertain:
                self._clear_frame(session)
        session.message_id = result.message_id
        self._clear_frame(session)
        session.frame = frame
        return True

    @staticmethod
    def _clear_frame(session: Session) -> None:
        session.frame = None
        read = session.read
        session.read = None
        if read is not None and not read.done() and not read.cancelling():
            read.cancel()

    async def _read_fixture(self, view: View, user_id: int) -> FixtureResult:
        if view.screen == Screen.MEMBERSHIP:
            return await self._membership.read_membership(user_id)
        if view.screen == Screen.SUBSCRIPTION:
            assert self._subscriptions is not None
            return await self._subscriptions.read_subscription(user_id)
        if view.screen == Screen.REGISTERED_DEVICES:
            assert self._devices is not None
            return await self._devices.read_devices(user_id)
        if view.screen == Screen.PAYMENT_HISTORY:
            assert self._payments is not None
            return await self._payments.read_payment_history(user_id)
        if view.screen == Screen.TRIAL:
            assert self._trial is not None
            return await self._trial.read_trial(user_id)
        return await self._source.read_quote(view.selection)

    async def _bounded_result(self, task: Task[FixtureResult]) -> FixtureResult | None:
        try:
            done, _ = await wait((task,), timeout=self._read_timeout)
            return task.result() if done and not task.cancelled() else None
        except Exception:
            return None
        finally:
            if not task.done() and not task.cancelling():
                task.cancel()

    async def _resolve(self, session: Session, view: View, pending: Frame, user_id: int) -> None:
        async with session.lock:
            if session.frame is not pending:
                return
            task = session.read = self._reads.start(
                lambda: self._read_fixture(view, user_id), owner=session
            )

        result = await self._bounded_result(task) if task is not None else None
        async with session.lock:
            if session.frame is not pending or session.read is not task:
                return
            session.read = None
            if view.screen == Screen.MEMBERSHIP:
                state = result if isinstance(result, Membership) else Membership.UNAVAILABLE
                final = View() if state is Membership.MEMBER else replace(view, membership=state)
            elif view.screen == Screen.SUBSCRIPTION:
                snapshot = (
                    result
                    if isinstance(result, SubscriptionSnapshot)
                    and valid_subscription(result, user_id)
                    else None
                )
                final = replace(view, subscription=snapshot, loading=False, failed=snapshot is None)
            elif view.screen == Screen.REGISTERED_DEVICES:
                devices = (
                    result
                    if isinstance(result, DeviceSnapshot)
                    and valid_devices(result, user_id, view.device_period_id)
                    else None
                )
                final = replace(view, devices=devices, loading=False, failed=devices is None)
            elif view.screen == Screen.PAYMENT_HISTORY:
                history = (
                    result
                    if isinstance(result, PaymentHistory) and valid_payment_history(result, user_id)
                    else None
                )
                final = replace(
                    view, payment_history=history, loading=False, failed=history is None
                )
            elif view.screen == Screen.TRIAL:
                status = (
                    result.status
                    if isinstance(result, TrialSnapshot)
                    and valid_trial(result, user_id, subscription_present=view.subscription_present)
                    else None
                )
                final = replace(
                    view,
                    trial_status=status if status is not None else TrialStatus.UNKNOWN,
                    loading=False,
                    failed=status is None,
                )
            else:
                final = (
                    replace(view, quote=result)
                    if isinstance(result, Quote) and valid_quote(result, view.selection)
                    else replace(view, failed=True)
                )
            shown = await self._show(session, self._render(session, final))
            if shown and view.screen == Screen.MEMBERSHIP and final.screen == Screen.HOME:
                session.admitted = True
