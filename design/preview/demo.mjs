export const demo = Object.freeze({
  until: '2026-12-28', snapshot: '2026-12-01', used: 36.8, total: 120,
  capacity: 5, bonus: 50, promo: 'DEMO50', account: 'DEMO-0284',
  referralUrl: 'https://example.invalid/telegram/invite?start=demo_0284_parallelvpn_preview_invitation',
});

export const kinds = { mobile: 'phone', computer: 'laptop', tablet: 'tablet' };

export function createDemoNotificationPreference() {
  let marketing = 'unset';
  return {
    get marketing() { return marketing; },
    choose(choice) {
      if (choice !== 'opted_in' && choice !== 'opted_out') return false;
      marketing = choice;
      return true;
    },
  };
}

export function createDemoSession({ empty = false } = {}) {
  let nextId = 3;
  let bonusApplied = false;
  let devices = empty ? [] : [
    { id: 1, kind: 'mobile', date: '2026-11-24' },
    { id: 2, kind: 'computer', date: '2026-11-28' },
  ];
  return {
    get devices() { return [...devices]; },
    get allowance() { return demo.total + (bonusApplied ? demo.bonus : 0); },
    get available() { return demo.capacity - devices.length; },
    add(kind) {
      if (devices.length >= demo.capacity || !Object.hasOwn(kinds, kind)) return false;
      devices.push({ id: nextId++, kind, date: demo.snapshot });
      return true;
    },
    remove(id) {
      const remaining = devices.filter(device => device.id !== id);
      if (remaining.length === devices.length) return false;
      devices = remaining;
      return true;
    },
    apply(code) {
      if (code.trim().toUpperCase() !== demo.promo) return 'promoInvalid';
      if (bonusApplied) return 'promoUsed';
      bonusApplied = true;
      return 'promoSuccess';
    },
  };
}
