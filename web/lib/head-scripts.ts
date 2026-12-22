/** Класс устройства и признак входа: до первой отрисовки, чтобы ничего не мигало */
export const BOOT = `(function () {
  var n = navigator, c = n.connection || {}, tier = null, root = document.documentElement;
  try { tier = localStorage.getItem('tier'); } catch (e) {}
  if (c.saveData) {
    tier = 'low';
  } else if (!tier) {
    tier = /2g|3g/.test(c.effectiveType) || n.deviceMemory <= 4 ? 'low'
         : n.deviceMemory >= 8 ? 'high' : 'mid';
  }
  root.dataset.tier = tier;
  if (/(^|; )signed=1/.test(document.cookie)) root.dataset.signed = '';
})();`

/** Кнопка «Подписаться»: работает до гидрации и после неё, React в этом не участвует */
export const FOLLOW = `(function () {
  document.addEventListener('submit', function (e) {
    var form = e.target.closest && e.target.closest('form[data-follow]');
    if (!form || !window.fetch) return;
    e.preventDefault();
    if (form.dataset.busy) return;
    var before = form.dataset.state;
    var next = before === 'on' ? 'off' : 'on';
    form.dataset.busy = '1';
    form.dataset.state = next;
    fetch(form.action, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'want=' + next
    }).then(function (r) {
      if (r.status === 401) location.href = '/api/v1/demo-login?next=' + encodeURIComponent(location.pathname);
      else if (!r.ok) throw new Error(r.status);
    }).catch(function () {
      form.dataset.state = before;
    }).then(function () { delete form.dataset.busy; });
  });
  document.addEventListener('DOMContentLoaded', function () {
    if (!('signed' in document.documentElement.dataset)) return;
    document.querySelectorAll('form[data-follow]').forEach(function (form) {
      fetch('/api/v1/me/follows/' + form.dataset.follow).then(function (r) { return r.json(); }).then(function (d) {
        if (!form.dataset.busy) form.dataset.state = d.state;
      }).catch(function () {});
    });
  });
})();`
