import { icon } from '../../packages/ui/icons.mjs';
import { kinds } from './demo.mjs';

export const resourceMessages = {
  subscription: 'subscription', traffic: 'traffic', devices: 'registration', quote: 'quoteSummary', payments: 'payments',
};
export const capitalize = word => word[0].toUpperCase() + word.slice(1);
const escape = value => String(value).replace(/[&<>"']/g, char =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const isolate = value => `<bdi dir="ltr">${escape(value)}</bdi>`;
const tile = symbol => `<span class="icon-tile">${icon(symbol)}</span>`;

export function createRecords(t, number, date, money) {
  const timed = (value, long) => value
    ? `<time datetime="${escape(value)}">${escape(date(value, long))}</time>` : t('notAvailable');
  const deviceName = device => `${t(device.kind)} ${number(device.id)}`;

  function stateMessage(result, resource) {
    if (result.state === 'ready') return '';
    const key = 'data' + capitalize(result.state);
    const message = result.state === 'stale' ? t(key, { date: date(result.asOf, true) }) : t(key);
    const retry = ['error', 'unavailable', 'staleQuote'].includes(result.state);
    return `<div class="data-message" data-state="${escape(result.state)}"><p>${message}</p>
      ${retry ? `<button class="button secondary" type="button" data-action="retry"
        aria-label="${escape(t('retryResource', { resource: t(resourceMessages[resource]) }))}">${t('retryRead')}</button>` : ''}</div>`;
  }

  function addDevice(result) {
    if (!result.value || !['ready', 'empty'].includes(result.state)) return '';
    return `<button class="button primary" type="button" data-action="add" ${result.value.available ? '' : 'disabled'}>
      ${icon('plus')}${t('addDevice')}</button>${result.value.available ? '' : `<p class="capacity-note">${t('capacity')}</p>`}`;
  }

  function subscription(result, detailed = false) {
    const value = result.value;
    const heading = `<h2 id="plan-name">${value ? isolate(value.name) : t('subscription')}</h2>`;
    if (!value) return heading + stateMessage(result, 'subscription');
    return `<div class="entitlement" data-lifecycle="${escape(value.status)}">${t('subscription')} · ${t('status' + capitalize(value.status))}</div>
      ${heading}
      ${detailed ? `<dl class="record-facts">
        <div><dt>${t('startsOn')}</dt><dd>${timed(value.startedAt, true)}</dd></div>
        <div><dt>${t('validUntil')}</dt><dd>${timed(value.until, true)}</dd></div>
      </dl>` : `<p class="term">${icon('calendar')} ${t('validUntil')} ${timed(value.until, true)}</p>`}
      ${stateMessage(result, 'subscription')}`;
  }

  function traffic(result, detailed = false) {
    const value = result.value;
    return `<div class="card-title">${tile('activity')}<h2 id="traffic-title">${t('traffic')}</h2></div>
      ${stateMessage(result, 'traffic')}
      ${value ? `<p class="metric-value"><strong>${number(value.used)}</strong>
        <span>${t('usedOf', { total: number(value.limit) })}</span></p>
        <div class="usage-bar" role="meter" aria-labelledby="traffic-title" aria-valuemin="0" aria-valuemax="${value.limit}"
          aria-valuenow="${value.used}" aria-valuetext="${escape(t('leftData', { value: number(value.remaining) }))}">
          <span style="--fill:${value.used / value.limit * 100}%"></span>
        </div>
        ${detailed ? `<dl class="record-facts">
          <div><dt>${t('trafficLimit')}</dt><dd>${t('dataAmount', { value: number(value.limit) })}</dd></div>
          <div><dt>${t('trafficRemaining')}</dt><dd>${t('dataAmount', { value: number(value.remaining) })}</dd></div>
        </dl>` : ''}
        <div class="metric-foot"><span>${t('leftData', { value: number(value.remaining) })}</span>
          <span>${t('usageSnapshot', { date: date(value.sampledAt) })}</span></div>` : ''}`;
  }

  function deviceSummary(result, compact = false) {
    const value = result.value;
    return `<div class="card-title">${compact ? tile('devices') : ''}<h2 id="registration-title">${t('registration')}</h2></div>
      ${!value || result.state === 'stale' ? stateMessage(result, 'devices') : ''}
      ${value ? `<p class="metric-value"><strong>${number(value.items.length)}</strong>
        <span>${t('deviceLimit', { total: number(value.capacity) })}</span></p>
        ${compact ? `<div class="slots" aria-hidden="true">${Array.from({ length: value.capacity }, (_, i) =>
          `<span${i < value.items.length ? ' class="filled"' : ''}></span>`).join('')}</div>
          <p class="metric-foot">${t('slotsAvailable', { count: number(value.available) })}</p>` : addDevice(result)}` : ''}`;
  }

  function deviceList(result) {
    const value = result.value;
    if (!value) return '';
    const rows = value.items.map(device => `<li class="item-row">
      ${tile(kinds[device.kind])}
      <div class="item-copy"><strong>${escape(deviceName(device))}</strong><span>${t('registered', { date: date(device.date, true) })}</span></div>
      ${result.state === 'ready' ? `<button type="button" class="button subtle" data-action="remove" data-device="${escape(device.id)}"
        aria-label="${escape(t('removeDevice', { name: deviceName(device) }))}">${t('remove')}</button>` : ''}
    </li>`).join('');
    return `<h2 id="device-list-title">${t('deviceList')}</h2>
      ${rows ? `<ul class="item-list">${rows}</ul>` : `<div class="empty">${tile('devices')}
        <div><strong>${t('noDevices')}</strong><p>${t('noDevicesDescription')}</p></div></div>`}`;
  }

  function quoteSummary(result, selection) {
    const { price, trafficGb, sample } = result.value ?? {};
    const empty = result.state === 'ready' ? t('quoteUnconfigured') : '—';
    return `<dl class="quote-summary" data-quote-state="${escape(result.state)}">
      <div><dt>${t('quoteTerm')}</dt><dd data-quote-term>${t('quoteDays', { value: number(selection.days) })}</dd></div>
      <div><dt>${t('planDeviceSlots')}</dt><dd data-quote-devices>${number(selection.devices)}</dd></div>
      <div><dt>${t('quotePrice')}</dt><dd data-quote-price>${price ? isolate(money(price.amount, price.currency)) : empty}</dd></div>
      <div><dt>${t('trafficLimit')}</dt><dd data-quote-traffic>${trafficGb != null ? t('dataAmount', { value: number(trafficGb) }) : empty}</dd></div>
    </dl>
    ${sample ? `<p class="quote-note" data-quote-sample>${t('quoteSampleNotice')}</p>` : ''}
    ${stateMessage(result, 'quote')}`;
  }

  function paymentList(result) {
    if (!result.value) return stateMessage(result, 'payments');
    return `${stateMessage(result, 'payments')}<ul class="item-list payment-list">${result.value.map(payment => `<li class="item-row">
      ${tile('calendar')}
      <div class="item-copy"><strong>${t('subscription')}</strong>
        <span>${timed(payment.date, true)}</span><span><code dir="ltr">${escape(payment.id)}</code></span></div>
      <div class="payment-value"><strong>${t('paymentAmountUnknown')}</strong>
        <span>${t(payment.status)}</span></div>
    </li>`).join('')}</ul>`;
  }

  return {
    deviceName, addDevice, subscription, subscriptionDetail: result => subscription(result, true),
    traffic, trafficDetail: result => traffic(result, true), deviceSummary,
    deviceMetric: result => deviceSummary(result, true), deviceList, quoteSummary, paymentList,
  };
}
