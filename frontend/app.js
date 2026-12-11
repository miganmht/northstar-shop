const $ = (selector) => document.querySelector(selector);
const state = { user: null, csrf: '', products: [], categories: [], cart: { items: [], count: 0, subtotal: '0.00' }, category: '', query: '', sort: 'featured', page: 1, signup: false, pendingProduct: null };
const money = (value) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(Number(value));
const label = (value) => value.replaceAll('-', ' ').replace(/\b\w/g, (c) => c.toUpperCase());
const escape = (value) => String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
let toastTimer;
let catalogRequest = 0;

function toast(message) {
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 4000);
}

async function api(path, { method = 'GET', body } = {}) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method, credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': state.csrf },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
  } catch { throw new Error('Cannot reach the shop. Check that both servers are running.'); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401) {
      state.user = null;
      state.cart = { items: [], count: 0, subtotal: '0.00' };
      renderAccount();
      renderCart();
    }
    if (response.status === 403) {
      const session = await fetch('/api/auth/session/').then((r) => r.json()).catch(() => null);
      if (session) state.csrf = session.csrfToken;
    }
    throw new Error(data.error || (response.status === 403 ? 'Your session changed. Please try again.' : 'Something went wrong. Please try again.'));
  }
  if (data.csrfToken) state.csrf = data.csrfToken;
  return data;
}

function imageMarkup(product, extra = '') {
  // Imported data stays text/attributes; only HTTPS images are allowed.
  const url = /^https:\/\//i.test(product.image_url) ? product.image_url : '';
  return url ? `<img src="${escape(url)}" alt="${escape(product.title)}" loading="lazy" ${extra}>` : '<span class="image-fallback">Image unavailable</span>';
}
document.addEventListener('error', (event) => {
  if (event.target.tagName === 'IMG') {
    const fallback = document.createElement('span');
    fallback.className = 'image-fallback';
    fallback.textContent = 'Image unavailable';
    event.target.replaceWith(fallback);
  }
}, true);

function renderAccount() {
  $('#account-label').textContent = state.user ? state.user.username : 'Sign in';
  $('#cart-count').textContent = state.cart.count;
}

async function loadCatalog() {
  const request = ++catalogRequest;
  $('#products').setAttribute('aria-busy', 'true');
  $('#result-count').textContent = 'Loading collection…';
  try {
    const params = new URLSearchParams({ q: state.query, category: state.category, sort: state.sort, page: state.page });
    const data = await api(`products/?${params}`);
    if (request !== catalogRequest) return;
    state.products = data.products;
    state.categories = data.categories;
    $('#result-count').textContent = `${data.total} products to discover`;
    $('#active-filter').textContent = [state.category ? label(state.category) : 'All products', state.query ? `“${state.query}”` : ''].filter(Boolean).join(' · ');
    $('#category-list').innerHTML = ['', ...data.categories].map((category) => `<button class="category-button ${category === state.category ? 'active' : ''}" data-category="${escape(category)}" aria-pressed="${category === state.category}">${category ? escape(label(category)) : 'All products'}</button>`).join('');
    document.querySelectorAll('.nav-category').forEach((button) => { button.classList.toggle('active', button.dataset.category === state.category); });
    $('#products').innerHTML = data.products.length ? data.products.map((product) => `
      <article class="product-card"><div class="product-visual"><button class="product-image-button" data-detail="${product.id}" aria-label="View ${escape(product.title)}">${imageMarkup(product)}</button>${Number(product.rating) >= 4.5 ? '<span class="product-tag">Top rated</span>' : ''}</div>
      <p class="product-category">${escape(label(product.category))}</p><button class="product-title" data-detail="${product.id}">${escape(product.title)}</button><div class="rating"><span aria-label="Rating">★</span> ${Number(product.rating).toFixed(1)} <span style="color:var(--muted)">/ 5</span></div><div class="product-bottom"><span class="price">${money(product.price)}</span><button class="add-button" data-add="${product.id}" ${product.stock < 1 ? 'disabled' : ''} aria-label="Add ${escape(product.title)} to cart">${product.stock < 1 ? 'Sold out' : '+ Add to cart'}</button></div></article>`).join('') : '<div class="empty-state"><h3>No finds just yet.</h3><p>Try another search or explore all departments.</p><button class="outline" data-reset>Clear filters</button></div>';
    $('#pagination').innerHTML = data.pages > 1 ? `<button class="outline" data-page="${state.page - 1}" ${state.page === 1 ? 'disabled' : ''}>Previous</button><span>Page ${state.page} of ${data.pages}</span><button class="outline" data-page="${state.page + 1}" ${state.page >= data.pages ? 'disabled' : ''}>Next</button>` : '';
  } catch (error) {
    if (request !== catalogRequest) return;
    $('#result-count').textContent = 'Collection unavailable';
    $('#products').innerHTML = `<div class="empty-state"><h3>We couldn’t load the collection.</h3><p>${escape(error.message)}</p><button class="outline" data-retry>Try again</button></div>`;
  } finally {
    if (request === catalogRequest) $('#products').setAttribute('aria-busy', 'false');
  }
}

function renderCart() {
  renderAccount();
  $('#cart-heading-count').textContent = `(${state.cart.count})`;
  $('#cart-items').innerHTML = state.cart.items.length ? state.cart.items.map(({ product, quantity, line_total }) => `
    <article class="cart-row">${imageMarkup(product)}<div class="cart-row-info"><h3>${escape(product.title)}</h3><p>${money(product.price)} each</p><div class="quantity-control"><button data-quantity="${product.id}" data-value="${quantity - 1}" aria-label="Decrease ${escape(product.title)} quantity" ${quantity <= 1 ? 'disabled' : ''}>−</button><span aria-label="Quantity">${quantity}</span><button data-quantity="${product.id}" data-value="${quantity + 1}" aria-label="Increase ${escape(product.title)} quantity" ${quantity >= Math.min(99, product.stock) ? 'disabled' : ''}>+</button></div></div><div><div class="cart-line-price">${money(line_total)}</div><button class="remove-button" data-remove="${product.id}" aria-label="Remove ${escape(product.title)} from cart">Remove</button></div></article>`).join('') : '<div class="empty-state"><h3>Your next favorite is waiting.</h3><p>Your cart is empty. Explore the collection and add something you love.</p></div>';
  $('#cart-summary').innerHTML = state.cart.items.length ? `<div class="summary-line"><span>Subtotal</span><span>${money(state.cart.subtotal)}</span></div><p>This is a demo shopping cart. Checkout, shipping, and payments are not available.</p><button class="outline" data-close="cart-dialog">Keep exploring</button>` : '<button class="outline" data-close="cart-dialog">Explore the collection</button>';
}

async function refreshCart() {
  if (state.user) state.cart = await api('cart/');
  renderCart();
}

function openAuth() {
  state.signup = false;
  renderAuth();
  $('#auth-dialog').showModal();
}
function renderAuth() {
  $('#auth-title').textContent = state.signup ? 'Make yourself at home.' : 'Welcome back.';
  $('#auth-subtitle').textContent = state.signup ? 'Create an account to start your own collection.' : 'Sign in to pick up where you left off.';
  $('#auth-submit').textContent = state.signup ? 'Create account' : 'Sign in';
  $('#auth-toggle').textContent = state.signup ? 'Already have an account? Sign in' : 'New here? Create an account';
  $('#password').autocomplete = state.signup ? 'new-password' : 'current-password';
  $('#password-hint').hidden = !state.signup;
  $('#auth-error').textContent = '';
}

async function addToCart(productId) {
  if (!state.user) {
    state.pendingProduct = productId;
    $('#product-dialog').close();
    openAuth();
    return;
  }
  state.cart = await api('cart/', { method: 'POST', body: { product_id: productId, quantity: 1 } });
  renderCart();
  toast('A good find, added to your cart.');
}

function showProduct(productId) {
  const product = state.products.find((p) => p.id === productId);
  if (!product) return;
  $('#product-detail').innerHTML = `<div class="detail-layout">${imageMarkup(product)}<div><div class="eyebrow">${escape(label(product.category))}</div><h2>${escape(product.title)}</h2><div class="rating"><span>★</span> ${Number(product.rating).toFixed(1)} / 5${product.brand ? ` · ${escape(product.brand)}` : ''}</div><p>${escape(product.description)}</p><div class="price">${money(product.price)}</div><p class="stock">${product.stock ? `${product.stock} available · Sample product` : 'Currently out of stock'}</p><button class="primary" data-add="${product.id}" ${product.stock < 1 ? 'disabled' : ''}>Add to cart</button></div></div>`;
  $('#product-dialog').showModal();
}

document.addEventListener('click', async (event) => {
  const button = event.target.closest('button');
  if (!button || button.disabled) return;
  try {
    if (button.dataset.close) { $(`#${button.dataset.close}`).close(); return; }
    if (button.hasAttribute('data-category')) {
      state.category = button.dataset.category;
      state.page = 1;
      await loadCatalog();
      if (button.classList.contains('nav-category')) $('#collection').scrollIntoView();
    } else if (button.dataset.add) {
      button.disabled = true;
      try { await addToCart(Number(button.dataset.add)); } finally { button.disabled = false; }
    } else if (button.dataset.detail) showProduct(Number(button.dataset.detail));
    else if (button.dataset.remove || button.dataset.quantity) {
      button.disabled = true;
      try {
        const id = button.dataset.remove || button.dataset.quantity;
        state.cart = await api(`cart/items/${id}/`, { method: button.dataset.remove ? 'DELETE' : 'PATCH', ...(button.dataset.quantity ? { body: { quantity: Number(button.dataset.value) } } : {}) });
        renderCart();
      } finally { button.disabled = false; }
    } else if (button.dataset.page) { state.page = Number(button.dataset.page); await loadCatalog(); $('#collection').scrollIntoView(); }
    else if (button.hasAttribute('data-reset')) { state.category = ''; state.query = ''; state.page = 1; $('#search').value = ''; await loadCatalog(); }
    else if (button.hasAttribute('data-retry')) await loadCatalog();
  } catch (error) { toast(error.message); }
});

$('#search-form').addEventListener('submit', (event) => { event.preventDefault(); state.query = $('#search').value.trim(); state.page = 1; loadCatalog(); $('#collection').scrollIntoView(); });
$('#sort').addEventListener('change', () => { state.sort = $('#sort').value; state.page = 1; loadCatalog(); });
$('#explore-button').addEventListener('click', () => $('#collection').scrollIntoView());
$('#back-top').addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
$('#account-button').addEventListener('click', () => {
  if (state.user) { $('#welcome-user').textContent = `Hello, ${state.user.username}.`; $('#account-dialog').showModal(); }
  else { state.pendingProduct = null; openAuth(); }
});
$('#cart-button').addEventListener('click', async () => {
  if (!state.user) { state.pendingProduct = null; openAuth(); return; }
  try { await refreshCart(); $('#cart-dialog').showModal(); } catch (error) { toast(error.message); }
});
$('#auth-toggle').addEventListener('click', () => { state.signup = !state.signup; renderAuth(); });
$('#auth-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  $('#auth-submit').disabled = true;
  $('#auth-error').textContent = '';
  try {
    const data = await api(`auth/${state.signup ? 'signup' : 'login'}/`, { method: 'POST', body: { username: $('#username').value.trim(), password: $('#password').value } });
    state.user = data.user;
    $('#password').value = '';
    $('#auth-dialog').close();
    renderAccount();
    await refreshCart();
    if (state.pendingProduct) { const pending = state.pendingProduct; state.pendingProduct = null; await addToCart(pending); }
    else toast(`Welcome, ${state.user.username}.`);
  } catch (error) {
    if ($('#auth-dialog').open) $('#auth-error').textContent = error.message;
    else toast(error.message);
  } finally { $('#auth-submit').disabled = false; }
});
$('#logout').addEventListener('click', async () => {
  $('#logout').disabled = true;
  try {
    await api('auth/logout/', { method: 'POST', body: {} });
    state.user = null;
    state.cart = { items: [], count: 0, subtotal: '0.00' };
    renderCart();
    $('#account-dialog').close();
    toast('You’ve been signed out. Your cart is saved.');
  } catch (error) { toast(error.message); }
  finally { $('#logout').disabled = false; }
});

async function init() {
  await loadCatalog();
  try {
    const data = await api('auth/session/');
    state.user = data.user;
    renderAccount();
    await refreshCart();
  } catch (error) { toast(error.message); }
}
init();
