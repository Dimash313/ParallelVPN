import { createDemoSession, demo } from './demo.mjs';

export const lifecycle = ['pending', 'active', 'expired', 'exhausted', 'suspended', 'revoked'];
export const scenarios = ['default', 'zero', 'empty', 'unknown', 'stale', 'unavailable', 'retry',
  ...lifecycle.filter(state => state !== 'active')];

const quota = {
  default: { used: 36.8, limit: 120, remaining: 83.2, sampledAt: '2026-12-01' },
  promo: { used: 36.8, limit: 170, remaining: 133.2, sampledAt: '2026-12-01' },
  zero: { used: 0, limit: 120, remaining: 120, sampledAt: '2026-12-01' },
  stale: { used: 24, limit: 120, remaining: 96, sampledAt: '2026-11-20' },
  exhausted: { used: 120, limit: 120, remaining: 0, sampledAt: '2026-12-01' },
};

const plans = [
  { id: 'parallel-standard', name: 'Parallel Standard', period: 'periodMonth', quota: 60, devices: 2, credits: 10 },
  { id: 'parallel-plus', name: 'Parallel Plus', period: 'periodMonth', quota: 120, devices: 5, credits: 20 },
  { id: 'parallel-extended', name: 'Parallel Extended', period: 'periodQuarter', quota: 250, devices: 8, credits: 45 },
];
const payments = [
  { id: 'DEMO-PAY-006', plan: 'Parallel Plus', date: '2026-11-28', credits: 20, status: 'paymentCompleted' },
  { id: 'DEMO-PAY-005', plan: 'Parallel Plus', date: '2026-11-27', credits: 20, status: 'paymentFailed' },
  { id: 'DEMO-PAY-004', plan: 'Parallel Standard', date: '2026-10-28', credits: 10, status: 'paymentRefunded' },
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
          name: 'Parallel Plus',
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
      case 'plans': return ready(plans);
      case 'payments': return ready(payments);
      default: throw new Error('Unknown preview resource');
    }
  }

  return {
    async read(resource, { scenario = 'default', retry = false, signal }) {
      await pause(delay, signal);
      signal.throwIfAborted();
      if (scenario === 'retry' && !retry) throw new Error('Sample read failure');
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
      function receive(resource, result) {
        if (request === active) publish(resource, result);
      }
      return Promise.all(resources.map(resource => Promise.resolve()
        .then(() => source.read(resource, { ...context, signal: request.signal }))
        .then(result => receive(resource, result), () => receive(resource, { state: 'error' }))));
    },
  };
}
