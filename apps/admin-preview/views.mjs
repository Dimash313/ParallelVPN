import { icon } from '../../packages/ui/icons.mjs';
import { demo, kinds } from '../../design/preview/demo.mjs';
import { regions } from '../../design/preview/locale.mjs';
import { cases, scopes, scenarios, healthScenarios, categories, campaignStates, unsetStates, deviceOptions,
  subscriptionTerms, rolePages } from './model.mjs';

export const symbols = {
  overview: 'home', accounts: 'profile', catalog: 'devices', promotions: 'bonuses',
  payments: 'calendar', support: 'help', audit: 'check', health: 'activity',
};

export const escape = value => String(value).replace(/[&<>"']/g,
  char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const tile = name => `<span class="icon-tile">${icon(name)}</span>`;
const item = (symbol, heading, detail, trailing = '') => `<li class="item-row">${tile(symbol)}
  <div class="item-copy"><strong>${heading}</strong><span>${detail}</span></div>${trailing}</li>`;
const code = value => `<bdi dir="ltr"><code>${escape(value)}</code></bdi>`;
const head = (symbol, title) => `<div class="card-title">${tile(symbol)}<h2>${title}</h2></div>`;
const options = (values, selected) => values.map(([value, name]) =>
  `<option value="${escape(value)}" ${String(selected) === String(value) ? 'selected' : ''}>${escape(name)}</option>`).join('');
const keyed = (values, l) => values.map(key => [key, l(key)]);
const select = (name, label, choices, selected, description) => `<label class="field"><span>${label}</span>
  <span class="field-select"><select name="${name}"${description ? ` aria-describedby="${description}"` : ''}>
    ${options(choices, selected)}</select>${icon('chevron')}</span></label>`;
const input = (name, label, value, attrs = '') => `<label class="field"><span>${label}</span>
  <input name="${name}" value="${escape(value)}" ${attrs}></label>`;

export function viewOverview({ l, t, role, session, date }) {
  const pages = rolePages[role].filter(page => page !== 'overview');
  return `<section class="hero card admin-hero">
    <div class="art" aria-hidden="true"><canvas class="geometry" data-family="mesh"></canvas></div>
    <div class="hero-copy">
      <p class="entitlement">${t('demo')} · ${l('session')}</p>
      <h1>${l('panel')}</h1><p>${l('roleHint')}</p>
    </div>
  </section>
  <section class="admin-section" aria-labelledby="sections-title">
    <h2 id="sections-title">${l('summaryCards')}</h2>
    <div class="nav-grid">${pages.map(page => `<a class="card section-card section-link" href="#${page}">
      ${tile(symbols[page])}<span><strong>${l(page)}</strong><span>${l(page + 'Hint')}</span></span></a>`).join('')}</div>
  </section>
  ${pages.includes('audit') ? `<section class="admin-section">${auditList(l, date, session.audit.slice(0, 3), 'activity')}</section>` : ''}`;
}

export function viewAccounts({ l, t, scenario }) {
  return `<div class="card section-card account-header">
    <div>${head('profile', l('redacted'))}<p>${code(demo.account)}</p></div>
    <div id="fixture-control">${select('scenario', l('fixture'), scenarios.map(key => [
      key, t('sample' + key[0].toUpperCase() + key.slice(1)),
    ]), scenario)}</div>
  </div>
  <div class="admin-columns admin-section">
    <section class="card section-card" aria-label="${t('subscription')}" data-resource="subscription"></section>
    <section class="card metric" aria-label="${t('traffic')}" data-resource="traffic"></section>
  </div>
  <section class="card section-card admin-section">
    ${head('devices', t('deviceList'))}<div data-resource="devices"></div>
  </section>`;
}

export function deviceList(result, t, number, date) {
  const hint = result.state === 'ready' ? '' : `<p data-state="${result.state}">${t(
    'data' + result.state[0].toUpperCase() + result.state.slice(1),
    { date: result.asOf ? date(result.asOf, true) : '' },
  )}</p>`;
  if (!result.value) return hint;
  const list = result.value.items.map(device => item(kinds[device.kind],
    escape(t(device.kind) + ' ' + number(device.id)), t('registered', { date: date(device.date, true) })));
  return hint + `<ul class="item-list">${list.join('')}</ul>`;
}

export function viewCatalog({ l, t, number, selection, placeholders }) {
  const radios = (values, name, chosen, caption) => values.map(value => `<label>
    <input type="radio" name="${name}" value="${value}" ${value === chosen ? 'checked' : ''}>
    <span>${caption(value)}</span></label>`).join('');
  return `<form id="catalog-form" class="subscription-builder" novalidate>
    <section class="card section-card builder-options" aria-label="${t('quoteOptions')}">
      <fieldset><legend>${t('quoteTerm')}</legend><div class="segments">
        ${radios(subscriptionTerms, 'days', selection.days, days => t('quoteDays', { value: number(days) }))}
      </div></fieldset>
      <fieldset class="builder-devices"><legend>${t('planDeviceSlots')}</legend><div class="segments">
        ${radios(deviceOptions, 'devices', selection.devices, number)}
      </div></fieldset>
    </section>
    <section class="card section-card">
      ${head('calendar', t('quoteSummary'))}<p>${l('catalogPolicy')}</p>
      <div class="form-grid catalog-controls">
        ${select('price', t('quotePrice'), keyed(unsetStates, l), placeholders.price)}
        ${select('allowance', t('trafficLimit'), keyed(unsetStates, l), placeholders.allowance)}
      </div>
      <button class="button primary" type="submit">${l('save')}</button>
    </section>
  </form>`;
}

function scopeField(draft, l, t, number) {
  const selected = draft.scopeValue;
  if (draft.scope === 'term') return select('scopeValue', t('quoteTerm'),
    subscriptionTerms.map(days => [days, t('quoteDays', { value: number(days) })]), selected);
  if (draft.scope === 'slots') return select('scopeValue', t('planDeviceSlots'),
    deviceOptions.map(slots => [slots, number(slots)]), selected);
  if (draft.scope === 'category') return select('scopeValue', l('category'), keyed(categories, l), selected);
  if (draft.scope === 'code') return input('scopeValue', l('code'), selected, 'maxlength="24" dir="ltr"');
  return '';
}

export function viewPromotions({ l, t, number, session, draft }) {
  const title = campaign => campaign.name || l('campaignDefault');
  return `<section class="card section-card campaign-selector">
    <div>${head('bonuses', l('campaigns'))}
      <div class="form-grid">${select('campaign', l('campaignChoice'),
        [['new', l('newCampaign')], ...session.campaigns.map(campaign => [campaign.id, title(campaign)])],
        draft.id ?? 'new')}</div>
    </div>
    <button class="button secondary" type="button" data-action="new">${icon('plus')}${l('newCampaign')}</button>
  </section>
  <form id="campaign-form" novalidate>
    <div class="admin-columns admin-section campaign-columns">
      <section class="card section-card">
        ${head('bonuses', l('campaignEditor'))}
        <div class="form-grid">
          ${input('name', l('name'), draft.name, 'maxlength="60" dir="auto"')}
          ${input('discount', l('discount'), draft.discount, 'type="number" min="1" max="100" step="1"')}
          ${select('scope', l('campaignScope'), keyed(scopes, l), draft.scope)}
          ${scopeField(draft, l, t, number)}
          ${select('state', l('status'), keyed(campaignStates, l), draft.state)}
        </div>
        <fieldset class="schedule"><legend>${l('schedule')}</legend><div class="form-grid">
          ${input('start', l('start'), draft.start, 'type="date"')}
          ${input('end', l('end'), draft.end, 'type="date"')}
        </div></fieldset>
        <div class="form-errors" role="alert"></div>
        <button class="button primary" type="submit">${l('save')}</button>
      </section>
      <section class="card section-card">
        ${head('activity', l('notification'))}<p>${l('notificationHint')}</p>
        <div class="form-grid">
          ${select('channel', l('channel'), keyed(['cabinet', 'telegram'], l), draft.channel)}
          ${select('audience', l('audience'), keyed(['all', 'eligible'], l), draft.audience, 'marketing-policy')}
          <p id="marketing-policy" class="quote-note">${l('marketingPolicy')}</p>
          ${input('subject', l('subject'), draft.subject, 'maxlength="80" dir="auto"')}
          <label class="field"><span>${l('message')}</span><textarea name="message" rows="3" maxlength="280" dir="auto">${escape(draft.message)}</textarea></label>
        </div>
        <div class="notification-card" role="group" aria-label="${l('notification')}">
          <div class="notification-meta"><span>ParallelVPN</span><span data-preview="channel"></span></div>
          <strong data-preview="subject" dir="auto"></strong><p data-preview="message" dir="auto"></p>
          <p class="notification-meta"><span data-preview="audience"></span><span data-preview="discount"></span></p>
        </div>
      </section>
    </div>
  </form>`;
}

export function viewPayments({ l }) {
  return `<section class="card section-card">${head('calendar', l('provider'))}
    <dl class="record-facts">
      <div><dt>${l('providerPolicy')}</dt><dd>${l('providerDisabled')}</dd></div>
      <div><dt>${l('providerRevision')}</dt><dd>${code('DEMO-POLICY-01')}</dd></div>
    </dl>
  </section>
  <section class="card section-card admin-section">${head('calendar', l('paymentHistory'))}
    <div data-resource="payments"></div>
  </section>`;
}

export function viewSupport({ l }) {
  return `<section class="card section-card">${head('help', l('support'))}
    <div class="faq-list">${cases.map(entry => `<details>
      <summary>${l(entry.subject)} ${icon('chevron')}</summary>
      <dl class="record-facts"><div><dt>${l('status')}</dt><dd>${l(entry.status)}</dd></div>
        <div><dt>${l('caseReference')}</dt><dd>${code(entry.account)}</dd></div>
        <div><dt>${l('scoped')}</dt><dd>${code(entry.id)}</dd></div></dl>
    </details>`).join('')}</div>
  </section>`;
}

function auditList(l, date, entries, title) {
  return `<div class="card section-card">${head('check', l(title))}
    <ul class="item-list">${entries.map(entry => item('check', l(entry.event), code(entry.id),
      `<span class="entry-meta">${entry.at ? date(entry.at, true) : l('session')}</span>`)).join('')}</ul>
  </div>`;
}

export function viewAudit({ l, date, session }) {
  return auditList(l, date, session.audit, 'audit');
}

const healthKey = (prefix, value) => prefix + value[0].toUpperCase() + value.slice(1);

export function viewHealthObservation({ l, language, observation }) {
  const { state, freshness, observedAt, lastState } = observation;
  const timestamp = observedAt && new Intl.DateTimeFormat(regions[language], {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
  }).format(new Date(observedAt));
  return `<dl class="record-facts health-facts">
    <div><dt>${l('healthSource')}</dt><dd data-health-state="${state}"><strong>${l(healthKey('healthState', state))}</strong></dd></div>
    <div><dt>${l('healthFreshness')}</dt><dd data-health-freshness="${freshness}">${l(healthKey('healthFresh', freshness))}</dd></div>
    ${timestamp ? `<div><dt>${l('healthObservedAt')}</dt><dd><time datetime="${observedAt}">${timestamp} <bdi dir="ltr">UTC</bdi></time></dd></div>` : ''}
    ${lastState ? `<div><dt>${l('healthLastState')}</dt><dd data-health-last-state="${lastState}">${l(healthKey('healthState', lastState))}</dd></div>` : ''}
  </dl>`;
}

export function viewHealth({ l, language, health }) {
  const choices = healthScenarios.map(key => [key, l(healthKey('healthScenario', key))]);
  return `<div class="admin-columns">
    <section class="card section-card" data-health-local>
      ${head('check', l('healthLocalFacts'))}
      <dl class="record-facts health-facts">
        <div><dt>${l('healthInterface')}</dt><dd>${l('healthRendered')}</dd></div>
        <div><dt>${l('healthMonitoring')}</dt><dd>${l('unconfigured')}</dd></div>
        <div><dt>${l('healthProvider')}</dt><dd data-health-provider="unknown">${l('healthStateUnknown')}</dd></div>
      </dl>
    </section>
    <section class="card section-card">
      ${head('activity', l('healthExamples'))}
      <p id="health-note">${l('healthNote')}</p>
      <div class="form-grid">${select('healthScenario', l('healthScenario'), choices, health.scenario, 'health-note')}</div>
      <div id="health-observation" role="status" aria-atomic="true">
        ${viewHealthObservation({ l, language, observation: health.observation })}
      </div>
    </section>
  </div>`;
}
