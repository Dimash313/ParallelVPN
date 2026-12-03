import { createDemoSession, demo, kinds } from './demo.mjs';

export const lifecycle = Object.freeze(['pending', 'active', 'expired', 'exhausted', 'suspended', 'revoked']);
export const scenarios = ['default', 'zero', 'empty', 'unknown', 'stale', 'unavailable', 'retry', 'quoteSample',
  ...lifecycle.filter(state => state !== 'active')];

const quota = {
  default: { used: 36.8, limit: 120, remaining: 83.2, sampledAt: '2026-12-01' },
  promo: { used: 36.8, limit: 170, remaining: 133.2, sampledAt: '2026-12-01' },
  zero: { used: 0, limit: 120, remaining: 120, sampledAt: '2026-12-01' },
  stale: { used: 24, limit: 120, remaining: 96, sampledAt: '2026-11-20' },
  exhausted: { used: 120, limit: 120, remaining: 0, sampledAt: '2026-12-01' },
};

export const subscriptionTerms = Object.freeze([30, 90, 180, 360]);
export const deviceOptions = Object.freeze(Array.from({ length: 10 }, (_, i) => i + 1));

export function validSelection(selection) {
  return subscriptionTerms.includes(selection?.days) && deviceOptions.includes(selection?.devices);
}

export function quoteForSelection(result, selection) {
  const quoted = result.value?.selection;
  if (result.state === 'stale' || (result.state === 'ready' &&
      (quoted?.days !== selection.days || quoted?.devices !== selection.devices))) {
    return { state: 'staleQuote' };
  }
  return result;
}

// Safety limits for synthetic display data, independent from product policy.
const maxDisplayNumber = 1_000_000_000;
const maxPayments = 100;
const currencies = new Set(Intl.supportedValuesOf('currency'));
const paymentStates = ['paymentCompleted', 'paymentFailed', 'paymentRefunded'];
const noValueStates = ['empty', 'unknown', 'unavailable', 'error'];
const readError = Object.freeze({ state: 'error' });

function ownValue(value, key) {
  const property = Object.getOwnPropertyDescriptor(value, key);
  if (property && !Object.hasOwn(property, 'value')) throw new TypeError('Expected display data');
  return property?.value;
}

function fields(value, ...keys) {
  if (value === null || typeof value !== 'object') return {};
  const prototype = Object.getPrototypeOf(value);
  if (prototype !== Object.prototype && prototype !== null) return {};
  return Object.fromEntries(keys.map(key => [key, ownValue(value, key)]));
}

function displayText(value) {
  return typeof value === 'string' && value.length > 0 && value.length <= 80 &&
    value === value.trim() && !/[\p{Cc}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u.test(value);
}

function displayNumber(value) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= maxDisplayNumber;
}

function displayDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith('0000')) return false;
  const parsed = new Date(value);
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function uniqueItems(value, maxLength, normalize) {
  if (!Array.isArray(value)) return null;
  const length = ownValue(value, 'length');
  if (!Number.isInteger(length) || length < 0 || length > maxLength) return null;
  const items = [];
  const ids = new Set();
  for (let i = 0; i < length; i++) {
    const item = normalize(ownValue(value, i));
    if (!item || ids.has(item.id)) return null;
    items.push(item);
    ids.add(item.id);
  }
  return items;
}

function subscriptionValue(value) {
  const { status, name, startedAt, until } = fields(value, 'status', 'name', 'startedAt', 'until');
  if (!lifecycle.includes(status) || !displayText(name) ||
      (startedAt !== null && !displayDate(startedAt)) || (until !== null && !displayDate(until)) ||
      (startedAt && until && startedAt > until)) return null;
  return { status, name, startedAt, until };
}

function trafficValue(value) {
  const { used, limit, remaining, sampledAt } = fields(value, 'used', 'limit', 'remaining', 'sampledAt');
  if (![used, limit, remaining].every(displayNumber) || limit === 0 ||
      used > limit || remaining > limit || !displayDate(sampledAt)) return null;
  // Only allow floating-point rounding noise. Keep the supplied values.
  if (Math.abs((limit - used) - remaining) > 4 * Number.EPSILON * limit) return null;
  return { used, limit, remaining, sampledAt };
}

function deviceValue(value) {
  const { id, kind, date } = fields(value, 'id', 'kind', 'date');
  if (!Number.isSafeInteger(id) || id < 1 || typeof kind !== 'string' ||
      !Object.hasOwn(kinds, kind) || !displayDate(date)) return null;
  return { id, kind, date };
}

function devicesValue(value) {
  const { items, capacity, available } = fields(value, 'items', 'capacity', 'available');
  if (!Number.isInteger(capacity) || capacity < 0 || capacity > deviceOptions.at(-1)) return null;
  const devices = uniqueItems(items, capacity, deviceValue);
  return devices && available === capacity - devices.length ? { items: devices, capacity, available } : null;
}

function paymentValue(value) {
  const { id, date, status } = fields(value, 'id', 'date', 'status');
  return displayText(id) && displayDate(date) && paymentStates.includes(status) ? { id, date, status } : null;
}

function normalizeQuote(value, state, selection, scenario) {
  if (!validSelection(selection)) return readError;
  // Stale quotes never publish old terms, even when they match the request.
  if (state === 'stale') return { state: 'staleQuote' };
  const quote = fields(value, 'selection', 'price', 'trafficGb', 'sample');
  const quoted = fields(quote.selection, 'days', 'devices');
  if (!validSelection(quoted)) return readError;
  const bound = quoteForSelection({ state, value: { selection: quoted } }, selection);
  if (bound.state === 'staleQuote') return bound;

  const sample = quote.sample === true && scenario === 'quoteSample';
  if ((quote.sample !== undefined && quote.sample !== false && !sample) ||
      (quote.trafficGb !== null && !displayNumber(quote.trafficGb))) return readError;
  let price = null;
  if (quote.price !== null) {
    const { amount, currency } = fields(quote.price, 'amount', 'currency');
    if (!sample || !displayNumber(amount) || !currencies.has(currency)) return readError;
    price = { amount, currency };
  }
  return { state, value: { selection: quoted, price, trafficGb: quote.trafficGb, ...(sample && { sample }) } };
}

const displayValues = {
  subscription: subscriptionValue,
  traffic: trafficValue,
  devices: devicesValue,
  payments: value => uniqueItems(value, maxPayments, paymentValue),
};

function normalizeResource(resource, incoming, { selection, scenario }) {
  try {
    const { state, value, asOf } = fields(incoming, 'state', 'value', 'asOf');
    if (resource !== 'quote' && !Object.hasOwn(displayValues, resource)) return readError;
    if (noValueStates.includes(state) && !(resource === 'devices' && state === 'empty' && value !== undefined)) {
      return value === undefined && asOf === undefined ? { state } : readError;
    }
    if (resource === 'quote' && (state === 'ready' || state === 'stale')) {
      if (asOf !== undefined && (state === 'ready' || !displayDate(asOf))) return readError;
      return normalizeQuote(value, state, selection, scenario);
    }
    if (!['ready', 'stale', 'empty'].includes(state) || !Object.hasOwn(displayValues, resource)) return readError;
    const display = displayValues[resource](value);
    if (!display || (resource === 'payments' && state === 'ready' && !display.length)) return readError;
    if (resource === 'devices' && ((state === 'empty' && display.items.length !== 0) ||
        (state === 'ready' && display.items.length === 0))) return readError;
    if (state === 'stale') {
      if (!displayDate(asOf) || (resource === 'traffic' && asOf < display.sampledAt)) return readError;
      return { state, value: display, asOf };
    }
    return asOf === undefined ? { state, value: display } : readError;
  } catch {
    return readError;
  }
}

// Isolated display samples for the development scenario. Missing pairs have
// no configured amounts or allowance. Values are never calculated from a term.
const quoteSamples = {
  '30/1': { price: { amount: 12.34, currency: 'USD' }, trafficGb: 37 },
  '90/3': { price: { amount: 56.78, currency: 'USD' }, trafficGb: 123 },
};

const payments = [
  { id: 'DEMO-PAY-006', date: '2026-11-28', status: 'paymentCompleted' },
  { id: 'DEMO-PAY-005', date: '2026-11-27', status: 'paymentFailed' },
  { id: 'DEMO-PAY-004', date: '2026-10-28', status: 'paymentRefunded' },
];

function pause(delay, signal) {
  return new Promise((resolve, reject) => {
    signal.throwIfAborted();
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', abort);
      resolve();
    }, delay);
    function abort() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener('abort', abort, { once: true });
  });
}

const ready = value => ({ state: 'ready', value });

/** Local fixture adapter. Reads return immutable-by-copy display outcomes. */
export function createFixtureSource({ delay = 180 } = {}) {
  const account = createDemoSession();
  const emptyAccount = createDemoSession({ empty: true });
  const sessionFor = scenario => scenario === 'empty' ? emptyAccount : account;

  function readFixture(resource, scenario) {
    if (scenario === 'unavailable') return { state: 'unavailable' };
    if (scenario === 'unknown' && ['subscription', 'traffic', 'devices'].includes(resource)) return { state: 'unknown' };
    if (scenario === 'empty' && resource !== 'devices') return { state: 'empty' };
    const session = sessionFor(scenario);
    switch (resource) {
      case 'subscription': {
        const status = lifecycle.includes(scenario) ? scenario : 'active';
        const value = {
          status,
          name: 'ParallelVPN',
          startedAt: status === 'pending' ? null : status === 'expired' ? '2026-10-28' : '2026-11-28',
          until: status === 'pending' ? null : status === 'expired' ? '2026-11-27' : demo.until,
        };
        return scenario === 'stale' ? { state: 'stale', value, asOf: '2026-11-30' } : ready(value);
      }
      case 'traffic': {
        const variant = ['zero', 'stale', 'exhausted'].includes(scenario)
          ? scenario : session.allowance === demo.total ? 'default' : 'promo';
        const value = quota[variant];
        return scenario === 'stale' ? { state: 'stale', value, asOf: value.sampledAt } : ready(value);
      }
      case 'devices': {
        const value = { items: session.devices, capacity: demo.capacity, available: session.available };
        if (scenario === 'stale') return { state: 'stale', value, asOf: '2026-11-30' };
        return { state: value.items.length ? 'ready' : 'empty', value };
      }
      case 'payments': return ready(payments);
      default: throw new Error('Unknown preview resource');
    }
  }

  return {
    async read(resource, { scenario = 'default', retry = false, signal, selection }) {
      await pause(delay, signal);
      signal.throwIfAborted();
      if (scenario === 'retry' && !retry) throw new Error('Sample read failure');
      if (resource === 'quote') {
        if (!validSelection(selection)) throw new RangeError('Unsupported subscription selection');
        if (scenario === 'unavailable') return { state: 'unavailable' };
        const value = { selection: { ...selection }, price: null, trafficGb: null };
        if (scenario === 'stale' && !retry) {
          return { state: 'stale', value: structuredClone({
            ...value, ...quoteSamples['30/1'], selection: { days: 30, devices: 1 }, sample: true,
          }) };
        }
        const sample = scenario === 'quoteSample' && quoteSamples[`${selection.days}/${selection.devices}`];
        return ready(sample ? structuredClone({ ...value, ...sample, sample: true }) : value);
      }
      return structuredClone(readFixture(resource, scenario));
    },
    async mutate(action, payload, { scenario = 'default', signal }) {
      signal.throwIfAborted();
      const session = sessionFor(scenario);
      if (action === 'promo') return session.apply(payload);
      if (['stale', 'unknown', 'unavailable'].includes(scenario)) return false;
      if (action === 'add') return session.add(payload);
      if (action === 'remove') return session.remove(payload);
      return false;
    },
  };
}

/** Scope a batch to the current view. Discard late results even if a source ignores abort. */
export function createResourceReader(source, publish) {
  let active;
  function cancel() {
    const previous = active;
    active = undefined;
    previous?.abort();
  }
  return {
    cancel,
    load(resources, context) {
      cancel();
      const request = active = new AbortController();
      const selection = context.selection && Object.freeze({ days: context.selection.days, devices: context.selection.devices });
      const options = { ...context, selection, signal: request.signal };
      function receive(resource, incoming) {
        if (request !== active) return;
        const result = normalizeResource(resource, incoming, options);
        if (request === active) publish(resource, result);
      }
      return Promise.all(resources.map(resource => Promise.resolve()
        .then(() => {
          request.signal.throwIfAborted();
          return source.read(resource, { ...options });
        })
        .then(result => receive(resource, result), () => receive(resource, readError))));
    },
  };
}
