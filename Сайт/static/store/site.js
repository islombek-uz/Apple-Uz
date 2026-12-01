const bagCount = document.querySelector('.bag-count');
const menuToggle = document.querySelector('.menu-toggle');
const navLinks = document.querySelector('.nav-links');

function dismissNotice(notice) {
  if (!notice || notice.classList.contains('is-dismissing')) return;
  notice.classList.add('is-dismissing');
  window.setTimeout(() => notice.remove(), 650);
}

for (const notice of document.querySelectorAll('.site-notice')) {
  notice.querySelector('.site-notice-dismiss')?.addEventListener('click', () => dismissNotice(notice));
  window.setTimeout(() => dismissNotice(notice), 5000);
}

function readBag() {
  try {
    const items = JSON.parse(localStorage.getItem('apple-bag') || '[]');
    return Array.isArray(items) ? items.filter((item) => item && typeof item === 'object' && !Array.isArray(item)) : [];
  } catch {
    return [];
  }
}

function renderBagCount() {
  const items = readBag();
  if (bagCount) bagCount.textContent = items.reduce((total, item) => {
    const quantity = Number(item.quantity);
    return total + (Number.isSafeInteger(quantity) && quantity > 0 && quantity <= 99 ? quantity : 0);
  }, 0);
}

for (const button of document.querySelectorAll('.add-to-bag')) {
  button.addEventListener('click', () => {
    const productId = Number(button.dataset.productId);
    if (!Number.isSafeInteger(productId) || productId < 1) return;

    const items = readBag();
    const existing = items.find((item) => Number(item.id) === productId);
    if (existing) existing.quantity = Math.min(99, (Number(existing.quantity) || 0) + 1);
    else items.push({ id: productId, name: button.dataset.product, price: Number(button.dataset.price), quantity: 1 });

    localStorage.setItem('apple-bag', JSON.stringify(items));
    renderBagCount();
    button.classList.add('added');
    button.setAttribute('aria-label', 'Savatga qo‘shildi');
    window.setTimeout(() => {
      button.classList.remove('added');
      button.removeAttribute('aria-label');
    }, 650);
  });
}

const bagButton = document.querySelector('.bag-button');
bagButton?.addEventListener('click', () => { window.location.href = '/cart/'; });

menuToggle?.addEventListener('click', () => {
  const expanded = menuToggle.getAttribute('aria-expanded') === 'true';
  menuToggle.setAttribute('aria-expanded', String(!expanded));
  navLinks?.classList.toggle('is-open', !expanded);
});

renderBagCount();
