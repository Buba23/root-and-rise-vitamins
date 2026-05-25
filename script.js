let products = [];
const apiBaseUrl = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";

const productGrid = document.querySelector("#product-grid");
const results = document.querySelector("#results");
const filterButtons = document.querySelectorAll(".filter");
const cartCount = document.querySelector("#cart-count");
const cartButton = document.querySelector("#cart-button");
const cartOverlay = document.querySelector("#cart-overlay");
const cartDrawer = document.querySelector("#cart-drawer");
const closeCartButton = document.querySelector("#close-cart");
const emptyCart = document.querySelector("#cart-empty");
const cartItemsContainer = document.querySelector("#cart-items");
const cartSummary = document.querySelector("#cart-summary");
const subtotalElement = document.querySelector("#subtotal");
const shippingElement = document.querySelector("#shipping");
const totalElement = document.querySelector("#total");
const shippingNote = document.querySelector("#shipping-note");
const checkoutToggle = document.querySelector("#checkout-toggle");
const checkoutForm = document.querySelector("#checkout-form");
const prefillNote = document.querySelector("#prefill-note");
const orderSuccess = document.querySelector("#order-success");
const confirmationText = document.querySelector("#confirmation-text");
const continueShopping = document.querySelector("#continue-shopping");
const customerWelcome = document.querySelector("#customer-welcome");
const checkInButton = document.querySelector("#check-in-button");
const checkOutButton = document.querySelector("#check-out-button");
const checkInOverlay = document.querySelector("#check-in-overlay");
const checkInModal = document.querySelector("#check-in-modal");
const closeCheckInButton = document.querySelector("#close-check-in");
const checkInForm = document.querySelector("#check-in-form");
const customerEmailInput = checkInForm.elements.customerEmail;
const billingDifferent = document.querySelector("#billing-different");
const billingFields = document.querySelector("#billing-fields");
const lookupStatus = document.querySelector("#lookup-status");
const checkInSuccess = document.querySelector("#check-in-success");
const checkInMessage = document.querySelector("#check-in-message");
const closeSuccessButton = document.querySelector("#close-success");
const accountOverlay = document.querySelector("#account-overlay");
const accountModal = document.querySelector("#account-modal");
const closeAccountButton = document.querySelector("#close-account");
const accountSubtitle = document.querySelector("#account-subtitle");
const orderHistory = document.querySelector("#order-history");
const adminAccess = document.querySelector("#admin-access");
const adminOverlay = document.querySelector("#admin-overlay");
const adminLoginModal = document.querySelector("#admin-login-modal");
const closeAdminLoginButton = document.querySelector("#close-admin-login");
const adminLoginForm = document.querySelector("#admin-login-form");
const adminLoginError = document.querySelector("#admin-login-error");
const adminDashboard = document.querySelector("#admin-dashboard");
const closeDashboardButton = document.querySelector("#close-dashboard");
const adminWelcome = document.querySelector("#admin-welcome");
const dashboardTabs = document.querySelectorAll(".dashboard-tab");
const adminOrdersPanel = document.querySelector("#admin-orders-panel");
const adminAdministratorsPanel = document.querySelector("#admin-administrators-panel");
const adminIntegrationsPanel = document.querySelector("#admin-integrations-panel");
const adminOrders = document.querySelector("#admin-orders");
const administratorList = document.querySelector("#administrator-list");
const addAdminForm = document.querySelector("#add-admin-form");
const addAdminError = document.querySelector("#add-admin-error");
const integrationReadiness = document.querySelector("#integration-readiness");
const integrationProducts = document.querySelector("#integration-products");
const cart = new Map();
let activeCustomer = null;
let activeCustomerRestorePromise = Promise.resolve();
let adminToken = null;
const activeCustomerSessionKey = "rootAndRiseActiveCustomerEmail";

function apiUrl(path) {
  return `${apiBaseUrl}${path}`;
}

function cardTemplate(product) {
  return `
    <article class="product-card" style="--product-tone: ${product.tone}; --jar-color: ${product.jar};">
      <div class="product-image">
        ${product.tag ? `<span class="product-tag">${product.tag}</span>` : ""}
        <div class="jar jar-${product.category}" aria-hidden="true">
          <span class="jar-cap"></span>
          <span class="jar-neck"></span>
          <span class="jar-pills jar-pills-top">
            <i></i><i></i><i></i><i></i>
          </span>
          <span class="jar-label">
            <small>Root & Rise</small>
            <strong>${product.name}</strong>
            <em>${product.label}</em>
          </span>
          <span class="jar-pills jar-pills-bottom">
            <i></i><i></i><i></i><i></i>
          </span>
        </div>
      </div>
      <div class="product-body">
        <p class="product-category">${product.label}</p>
        <h3>${product.name}</h3>
        <p class="product-detail">${product.detail}</p>
        <div class="product-footer">
          <span class="product-price">$${product.price.toFixed(2)}</span>
          <button class="add-button" type="button" data-product="${product.name}" aria-label="Add ${product.name} to cart">Add to cart</button>
        </div>
      </div>
    </article>
  `;
}

function renderProducts(category = "all") {
  const filtered = category === "all"
    ? products
    : products.filter((product) => product.category === category);

  productGrid.innerHTML = filtered.map(cardTemplate).join("");
  results.textContent = `Showing ${filtered.length} of ${products.length} products`;
}

async function loadProducts() {
  try {
    const response = await fetch(apiUrl("/api/products"));
    if (!response.ok) throw new Error("Product catalog could not be loaded.");
    products = await response.json();
    renderProducts();
  } catch (error) {
    productGrid.innerHTML = '<p class="catalog-error">Unable to load products. Start the store server with <strong>python server.py</strong>, then refresh this page.</p>';
    results.textContent = "Catalog unavailable";
  }
}

function formatPrice(amount) {
  return `$${amount.toFixed(2)}`;
}

function getCartTotals() {
  const lineItems = Array.from(cart.values());
  const itemCount = lineItems.reduce((count, item) => count + item.quantity, 0);
  const subtotal = lineItems.reduce((sum, item) => sum + (item.price * item.quantity), 0);
  const shipping = itemCount === 0 || subtotal >= 60 ? 0 : 6.95;

  return { itemCount, subtotal, shipping, total: subtotal + shipping };
}

function cartItemTemplate(product) {
  return `
    <article class="cart-item">
      <div class="cart-product-pill jar-${product.category}" aria-hidden="true">
        <span></span>
      </div>
      <div class="cart-item-detail">
        <p>${product.label}</p>
        <h3>${product.name}</h3>
        <span>${formatPrice(product.price)}</span>
        <div class="quantity-controls" aria-label="Quantity controls for ${product.name}">
          <button type="button" data-action="decrease" data-product="${product.name}" aria-label="Decrease ${product.name} quantity">-</button>
          <b>${product.quantity}</b>
          <button type="button" data-action="increase" data-product="${product.name}" aria-label="Increase ${product.name} quantity">+</button>
          <button class="remove-item" type="button" data-action="remove" data-product="${product.name}">Remove</button>
        </div>
      </div>
      <strong class="line-total">${formatPrice(product.price * product.quantity)}</strong>
    </article>
  `;
}

function renderCart() {
  const totals = getCartTotals();
  const lineItems = Array.from(cart.values());

  cartCount.textContent = totals.itemCount;
  cartButton.setAttribute("aria-label", `Shopping cart, ${totals.itemCount} items`);
  emptyCart.hidden = totals.itemCount > 0;
  cartSummary.hidden = totals.itemCount === 0;
  cartItemsContainer.innerHTML = lineItems.map(cartItemTemplate).join("");

  if (totals.itemCount === 0) {
    checkoutForm.hidden = true;
    checkoutToggle.hidden = false;
  }

  subtotalElement.textContent = formatPrice(totals.subtotal);
  shippingElement.textContent = totals.shipping === 0 ? "Free" : formatPrice(totals.shipping);
  totalElement.textContent = formatPrice(totals.total);
  shippingNote.textContent = totals.shipping === 0
    ? "You qualify for free shipping."
    : `Add ${formatPrice(60 - totals.subtotal)} more for free shipping.`;
}

function openCart() {
  fillCheckoutFromActiveCustomer();
  cartOverlay.hidden = false;
  cartDrawer.classList.add("open");
  cartDrawer.setAttribute("aria-hidden", "false");
  document.body.classList.add("cart-open");
  closeCartButton.focus();
}

function closeCart() {
  cartDrawer.classList.remove("open");
  cartDrawer.setAttribute("aria-hidden", "true");
  cartOverlay.hidden = true;
  document.body.classList.remove("cart-open");
}

function openCheckIn() {
  closeCart();
  checkInOverlay.hidden = false;
  checkInModal.classList.add("open");
  checkInModal.setAttribute("aria-hidden", "false");
  document.body.classList.add("modal-open");
  checkInForm.querySelector("input").focus();
}

function closeCheckIn() {
  checkInModal.classList.remove("open");
  checkInModal.setAttribute("aria-hidden", "true");
  checkInOverlay.hidden = true;
  document.body.classList.remove("modal-open");
}

function setBillingFields(isRequired) {
  billingFields.hidden = !isRequired;
  billingFields.querySelectorAll("input").forEach((input) => {
    input.required = isRequired;
  });
}

function emailKey(email) {
  return email.trim().toLowerCase();
}

function populateCustomerForm(customer) {
  checkInForm.elements.customerEmail.value = customer.customerEmail || "";
  checkInForm.elements.customerName.value = customer.customerName || "";
  checkInForm.elements.customerPhone.value = customer.customerPhone || "";
  checkInForm.elements.homeAddress.value = customer.homeAddress || "";
  checkInForm.elements.homeCity.value = customer.homeCity || "";
  checkInForm.elements.homeState.value = customer.homeState || "";
  checkInForm.elements.homeZip.value = customer.homeZip || "";
  billingDifferent.checked = Boolean(customer.billingDifferent);
  setBillingFields(billingDifferent.checked);
  checkInForm.elements.billingAddress.value = customer.billingAddress || "";
  checkInForm.elements.billingCity.value = customer.billingCity || "";
  checkInForm.elements.billingState.value = customer.billingState || "";
  checkInForm.elements.billingZip.value = customer.billingZip || "";
}

function setActiveCustomer(customer) {
  activeCustomer = customer;
  window.sessionStorage.setItem(activeCustomerSessionKey, customer.customerEmail);
  customerWelcome.textContent = `Welcome, ${customer.customerName}`;
  customerWelcome.hidden = false;
  checkInButton.hidden = true;
  checkOutButton.classList.add("active-customer");
}

function clearActiveCustomer() {
  activeCustomer = null;
  window.sessionStorage.removeItem(activeCustomerSessionKey);
  prefillNote.hidden = true;
  customerWelcome.hidden = true;
  customerWelcome.textContent = "";
  checkInButton.hidden = false;
  checkOutButton.classList.remove("active-customer");
  closeAccount();
}

function fillCheckoutFromActiveCustomer() {
  if (!activeCustomer) {
    prefillNote.hidden = true;
    return;
  }

  checkoutForm.elements.name.value = activeCustomer.customerName || "";
  checkoutForm.elements.email.value = activeCustomer.customerEmail || "";
  checkoutForm.elements.phone.value = activeCustomer.customerPhone || "";
  checkoutForm.elements.address.value = activeCustomer.homeAddress || "";
  checkoutForm.elements.city.value = activeCustomer.homeCity || "";
  checkoutForm.elements.state.value = activeCustomer.homeState || "";
  checkoutForm.elements.zip.value = activeCustomer.homeZip || "";
  prefillNote.hidden = false;
}

async function restoreActiveCustomer() {
  const email = window.sessionStorage.getItem(activeCustomerSessionKey);
  if (!email) return;

  try {
    const response = await fetch(apiUrl(`/api/customers/lookup?email=${encodeURIComponent(email)}`));
    const result = await response.json();
    if (response.ok && result.found) {
      setActiveCustomer(result.customer);
      return;
    }
  } catch (error) {
    return;
  }

  clearActiveCustomer();
}

function clearCustomerDetails() {
  checkInForm.elements.customerName.value = "";
  checkInForm.elements.customerPhone.value = "";
  checkInForm.elements.homeAddress.value = "";
  checkInForm.elements.homeCity.value = "";
  checkInForm.elements.homeState.value = "";
  checkInForm.elements.homeZip.value = "";
  billingDifferent.checked = false;
  setBillingFields(false);
  checkInForm.elements.billingAddress.value = "";
  checkInForm.elements.billingCity.value = "";
  checkInForm.elements.billingState.value = "";
  checkInForm.elements.billingZip.value = "";
}

function statusLabel(status) {
  return status.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function orderTemplate(order) {
  const date = new Date(order.createdAt).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric"
  });
  const items = order.items.map((item) => `
    <li>
      <span>${item.product_name} <small>x${item.quantity}</small></span>
      <strong>${formatPrice(item.line_total)}</strong>
    </li>
  `).join("");

  return `
    <article class="history-order">
      <div class="history-order-head">
        <div>
          <h3>${order.orderNumber}</h3>
          <p>${date}</p>
        </div>
        <div class="order-badges">
          <span class="status-badge status-${order.status}">${statusLabel(order.status)}</span>
          <span class="status-badge">${statusLabel(order.paymentStatus)}</span>
          <span class="status-badge">${statusLabel(order.fulfillmentStatus)}</span>
        </div>
      </div>
      <ul>${items}</ul>
      <div class="history-total"><span>Order total</span><strong>${formatPrice(order.total)}</strong></div>
    </article>
  `;
}

async function openAccount() {
  if (!activeCustomer) return;

  closeCart();
  accountSubtitle.textContent = activeCustomer.customerName;
  orderHistory.innerHTML = '<p class="history-loading">Loading your orders...</p>';
  accountOverlay.hidden = false;
  accountModal.classList.add("open");
  accountModal.setAttribute("aria-hidden", "false");
  document.body.classList.add("modal-open");

  try {
    const response = await fetch(apiUrl(`/api/customers/orders?email=${encodeURIComponent(activeCustomer.customerEmail)}`));
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to load orders.");

    orderHistory.innerHTML = result.orders.length
      ? result.orders.map(orderTemplate).join("")
      : '<div class="history-empty"><h3>No orders yet</h3><p>Your placed orders and their status will appear here.</p></div>';
  } catch (error) {
    orderHistory.innerHTML = `<p class="history-error">${error.message || "Unable to load your orders right now."}</p>`;
  }
}

function closeAccount() {
  accountModal.classList.remove("open");
  accountModal.setAttribute("aria-hidden", "true");
  accountOverlay.hidden = true;
  if (!checkInModal.classList.contains("open")) {
    document.body.classList.remove("modal-open");
  }
}

function adminHeaders() {
  return {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${adminToken}`
  };
}

function openAdminLogin() {
  closeCart();
  closeCheckIn();
  closeAccount();
  adminLoginError.hidden = true;
  adminOverlay.hidden = false;
  adminLoginModal.classList.add("open");
  adminLoginModal.setAttribute("aria-hidden", "false");
  document.body.classList.add("modal-open");
  adminLoginForm.elements.email.focus();
}

function closeAdminLogin() {
  adminLoginModal.classList.remove("open");
  adminLoginModal.setAttribute("aria-hidden", "true");
  if (!adminDashboard.classList.contains("open")) {
    adminOverlay.hidden = true;
    document.body.classList.remove("modal-open");
  }
}

function closeDashboard() {
  adminDashboard.classList.remove("open");
  adminDashboard.setAttribute("aria-hidden", "true");
  adminOverlay.hidden = true;
  document.body.classList.remove("modal-open");
  adminToken = null;
  adminLoginForm.reset();
}

function adminOrderTemplate(order) {
  const options = ["awaiting_payment", "received", "processing", "shipped", "completed", "cancelled"]
    .map((status) => `<option value="${status}" ${status === order.status ? "selected" : ""}>${statusLabel(status)}</option>`)
    .join("");
  const items = order.items.map((item) => `${item.product_name} x${item.quantity}`).join(", ");
  const date = new Date(order.createdAt).toLocaleDateString();

  return `
    <article class="admin-order">
      <div>
        <h3>${order.orderNumber}</h3>
        <p>${order.customerName} &middot; ${order.customerEmail}</p>
        <small>${date} &middot; ${items}</small>
        <div class="admin-badges">
          <span class="status-badge">${statusLabel(order.paymentStatus)}</span>
          <span class="status-badge">${statusLabel(order.fulfillmentStatus)}</span>
        </div>
      </div>
      <strong>${formatPrice(order.total)}</strong>
      <label>
        Status
        <select data-order-id="${order.id}">${options}</select>
      </label>
    </article>
  `;
}

async function loadAdminOrders() {
  adminOrders.innerHTML = '<p class="history-loading">Loading orders...</p>';
  try {
    const response = await fetch(apiUrl("/api/admin/orders"), { headers: adminHeaders() });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to load orders.");
    adminOrders.innerHTML = result.length
      ? result.map(adminOrderTemplate).join("")
      : '<div class="history-empty"><h3>No orders yet</h3><p>Submitted customer orders will appear here.</p></div>';
  } catch (error) {
    adminOrders.innerHTML = `<p class="history-error">${error.message}</p>`;
  }
}

function administratorTemplate(administrator) {
  return `
    <article class="administrator-row">
      <div>
        <h3>${administrator.name}</h3>
        <p>${administrator.email}</p>
      </div>
      <form class="password-reset-form" data-admin-id="${administrator.id}">
        <input type="password" name="password" minlength="8" required placeholder="New password" aria-label="New password for ${administrator.name}" />
        <button type="submit">Update password</button>
      </form>
    </article>
  `;
}

async function loadAdministrators() {
  administratorList.innerHTML = '<p class="history-loading">Loading administrators...</p>';
  try {
    const response = await fetch(apiUrl("/api/admin/administrators"), { headers: adminHeaders() });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to load administrators.");
    administratorList.innerHTML = result.map(administratorTemplate).join("");
  } catch (error) {
    administratorList.innerHTML = `<p class="history-error">${error.message}</p>`;
  }
}

function integrationProductTemplate(product) {
  return `
    <form class="integration-product" data-product-id="${product.id}">
      <label>
        ${product.name}
        <input type="text" name="shopifyVariantId" value="${product.shopify_variant_id || ""}" required placeholder="gid://shopify/ProductVariant/..." />
      </label>
      <button type="submit">Save mapping</button>
    </form>
  `;
}

async function loadIntegrations() {
  integrationReadiness.innerHTML = '<p class="history-loading">Checking integrations...</p>';
  integrationProducts.innerHTML = "";
  try {
    const response = await fetch(apiUrl("/api/admin/integrations"), { headers: adminHeaders() });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to load integrations.");
    const mappedCount = result.products.filter((product) => product.shopify_variant_id).length;
    integrationReadiness.innerHTML = `
      <h3>Payment and fulfillment readiness</h3>
      <p><strong>Stripe:</strong> ${result.stripeConfigured ? "Configured" : "Needs secret key and webhook secret"}</p>
      <p><strong>Supliful via Shopify:</strong> ${result.shopifyConfigured ? "Configured" : "Needs Shopify store domain and Admin API token"}</p>
      <p><strong>Product mappings:</strong> ${mappedCount} of ${result.products.length} products mapped to Shopify variants.</p>
      <small>Only map variants published from Supliful to Shopify.</small>
    `;
    integrationProducts.innerHTML = result.products.map(integrationProductTemplate).join("");
  } catch (error) {
    integrationReadiness.innerHTML = `<p class="history-error">${error.message}</p>`;
  }
}

async function openDashboard(administrator) {
  closeAdminLogin();
  adminWelcome.textContent = `Signed in as ${administrator.name}`;
  adminDashboard.classList.add("open");
  adminDashboard.setAttribute("aria-hidden", "false");
  adminOverlay.hidden = false;
  document.body.classList.add("modal-open");
  await loadAdminOrders();
  await loadAdministrators();
  await loadIntegrations();
}

async function lookUpCustomerByEmail() {
  const email = emailKey(customerEmailInput.value);
  if (!email || !customerEmailInput.validity.valid) {
    lookupStatus.textContent = "";
    return;
  }

  try {
    const response = await fetch(apiUrl(`/api/customers/lookup?email=${encodeURIComponent(email)}`));
    if (!response.ok) throw new Error("Lookup failed.");
    const result = await response.json();

    if (result.found) {
      setActiveCustomer(result.customer);
      populateCustomerForm(result.customer);
      fillCheckoutFromActiveCustomer();
      lookupStatus.textContent = "Welcome back. Your saved details have been filled in.";
      lookupStatus.classList.add("matched");
    } else {
      clearActiveCustomer();
      clearCustomerDetails();
      lookupStatus.textContent = "New customer. Please complete your details.";
      lookupStatus.classList.remove("matched");
    }
  } catch (error) {
    lookupStatus.textContent = "Customer lookup is unavailable. Please try again.";
    lookupStatus.classList.remove("matched");
  }
}

filterButtons.forEach((button) => {
  button.addEventListener("click", () => {
    filterButtons.forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    renderProducts(button.dataset.category);
  });
});

productGrid.addEventListener("click", (event) => {
  const addButton = event.target.closest(".add-button");
  if (!addButton) return;

  const selectedProduct = products.find((product) => product.name === addButton.dataset.product);
  const currentItem = cart.get(selectedProduct.name);
  orderSuccess.hidden = true;
  cart.set(selectedProduct.name, {
    ...selectedProduct,
    quantity: currentItem ? currentItem.quantity + 1 : 1
  });
  renderCart();
  addButton.textContent = "Added";
  window.setTimeout(() => {
    addButton.textContent = "Add to cart";
  }, 500);
});

cartButton.addEventListener("click", openCart);
customerWelcome.addEventListener("click", openAccount);
adminAccess.addEventListener("click", openAdminLogin);
checkOutButton.addEventListener("click", () => {
  closeCart();
  closeCheckIn();
  cart.clear();
  clearActiveCustomer();
  renderCart();
  checkoutForm.reset();
  checkoutForm.hidden = true;
  orderSuccess.hidden = true;
  checkInForm.reset();
  clearCustomerDetails();
  checkInForm.hidden = false;
  checkInSuccess.hidden = true;
  prefillNote.hidden = true;
  setBillingFields(false);
  checkOutButton.textContent = "Checked Out";
  checkOutButton.classList.add("confirmed");
  window.setTimeout(() => {
    checkOutButton.textContent = "Check Out";
    checkOutButton.classList.remove("confirmed");
  }, 1600);
});
closeCartButton.addEventListener("click", closeCart);
cartOverlay.addEventListener("click", closeCart);
closeAccountButton.addEventListener("click", closeAccount);
accountOverlay.addEventListener("click", closeAccount);
closeAdminLoginButton.addEventListener("click", closeAdminLogin);
closeDashboardButton.addEventListener("click", closeDashboard);
adminOverlay.addEventListener("click", () => {
  if (adminDashboard.classList.contains("open")) {
    closeDashboard();
  } else {
    closeAdminLogin();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && cartDrawer.classList.contains("open")) {
    closeCart();
    cartButton.focus();
  }
  if (event.key === "Escape" && checkInModal.classList.contains("open")) {
    closeCheckIn();
    checkInButton.focus();
  }
  if (event.key === "Escape" && accountModal.classList.contains("open")) {
    closeAccount();
    customerWelcome.focus();
  }
  if (event.key === "Escape" && adminDashboard.classList.contains("open")) {
    closeDashboard();
    adminAccess.focus();
  } else if (event.key === "Escape" && adminLoginModal.classList.contains("open")) {
    closeAdminLogin();
    adminAccess.focus();
  }
});

cartItemsContainer.addEventListener("click", (event) => {
  const control = event.target.closest("button[data-action]");
  if (!control) return;

  const item = cart.get(control.dataset.product);
  if (!item) return;

  if (control.dataset.action === "increase") {
    item.quantity += 1;
  } else if (control.dataset.action === "decrease") {
    item.quantity -= 1;
    if (item.quantity === 0) cart.delete(item.name);
  } else {
    cart.delete(item.name);
  }

  renderCart();
});

checkoutToggle.addEventListener("click", async () => {
  await activeCustomerRestorePromise;
  checkoutForm.hidden = false;
  checkoutToggle.hidden = true;
  fillCheckoutFromActiveCustomer();
  checkoutForm.querySelector("input").focus();
});

checkoutForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(checkoutForm);
  const customerName = formData.get("name");
  const payload = {
    name: customerName,
    email: formData.get("email"),
    phone: formData.get("phone"),
    address: formData.get("address"),
    city: formData.get("city"),
    state: formData.get("state"),
    zip: formData.get("zip"),
    items: Array.from(cart.values()).map((item) => ({
      productId: item.id,
      quantity: item.quantity
    }))
  };

  try {
    const response = await fetch(apiUrl("/api/checkout/session"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to begin secure checkout.");
    window.location.assign(result.checkoutUrl);
  } catch (error) {
    window.alert(error.message || "Unable to begin secure checkout right now.");
  }
});

continueShopping.addEventListener("click", () => {
  orderSuccess.hidden = true;
  checkoutToggle.hidden = false;
  emptyCart.hidden = false;
  closeCart();
});

checkInButton.addEventListener("click", () => {
  checkInForm.hidden = false;
  checkInSuccess.hidden = true;
  lookupStatus.textContent = "";
  if (activeCustomer) {
    populateCustomerForm(activeCustomer);
    lookupStatus.textContent = "Your checked-in customer details have been filled in.";
    lookupStatus.classList.add("matched");
  }
  openCheckIn();
});
closeCheckInButton.addEventListener("click", closeCheckIn);
checkInOverlay.addEventListener("click", closeCheckIn);
billingDifferent.addEventListener("change", () => {
  setBillingFields(billingDifferent.checked);
});
customerEmailInput.addEventListener("change", lookUpCustomerByEmail);
customerEmailInput.addEventListener("blur", lookUpCustomerByEmail);

checkInForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const customer = new FormData(checkInForm);
  const customerName = customer.get("customerName");
  const customerEmail = customer.get("customerEmail");
  const customerRecord = {
    ...Object.fromEntries(customer.entries()),
    billingDifferent: billingDifferent.checked
  };

  try {
    const response = await fetch(apiUrl("/api/customers/check-in"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(customerRecord)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to save customer details.");

    setActiveCustomer(result.customer);
    fillCheckoutFromActiveCustomer();
    checkInMessage.textContent = `${customerName}, your customer file has been saved. We will recognize ${customerEmail} on your next check in.`;
    checkInForm.hidden = true;
    checkInSuccess.hidden = false;
  } catch (error) {
    lookupStatus.textContent = error.message || "Unable to save customer details right now.";
    lookupStatus.classList.remove("matched");
  }
});

closeSuccessButton.addEventListener("click", () => {
  closeCheckIn();
  checkInForm.reset();
  clearCustomerDetails();
  lookupStatus.textContent = "";
  setBillingFields(false);
});

adminLoginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(adminLoginForm).entries());
  adminLoginError.hidden = true;

  try {
    const response = await fetch(apiUrl("/api/admin/login"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Administrator sign in failed.");
    adminToken = result.token;
    await openDashboard(result.administrator);
  } catch (error) {
    adminLoginError.textContent = error.message;
    adminLoginError.hidden = false;
  }
});

dashboardTabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    dashboardTabs.forEach((item) => item.classList.remove("active"));
    tab.classList.add("active");
    adminOrdersPanel.classList.toggle("active", tab.dataset.panel === "orders");
    adminAdministratorsPanel.classList.toggle("active", tab.dataset.panel === "administrators");
    adminIntegrationsPanel.classList.toggle("active", tab.dataset.panel === "integrations");
  });
});

adminOrders.addEventListener("change", async (event) => {
  const statusSelect = event.target.closest("select[data-order-id]");
  if (!statusSelect) return;

  try {
    const response = await fetch(apiUrl(`/api/admin/orders/${statusSelect.dataset.orderId}/status`), {
      method: "PATCH",
      headers: adminHeaders(),
      body: JSON.stringify({ status: statusSelect.value })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to update status.");
  } catch (error) {
    window.alert(error.message);
    await loadAdminOrders();
  }
});

addAdminForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  addAdminError.hidden = true;
  try {
    const response = await fetch(apiUrl("/api/admin/administrators"), {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(Object.fromEntries(new FormData(addAdminForm).entries()))
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to add administrator.");
    addAdminForm.reset();
    await loadAdministrators();
  } catch (error) {
    addAdminError.textContent = error.message;
    addAdminError.hidden = false;
  }
});

administratorList.addEventListener("submit", async (event) => {
  const form = event.target.closest(".password-reset-form");
  if (!form) return;
  event.preventDefault();

  try {
    const response = await fetch(apiUrl(`/api/admin/administrators/${form.dataset.adminId}/password`), {
      method: "PATCH",
      headers: adminHeaders(),
      body: JSON.stringify({ password: form.elements.password.value })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to update password.");
    form.reset();
    window.alert("Administrator password updated.");
  } catch (error) {
    window.alert(error.message);
  }
});

integrationProducts.addEventListener("submit", async (event) => {
  const form = event.target.closest(".integration-product");
  if (!form) return;
  event.preventDefault();
  try {
    const response = await fetch(apiUrl(`/api/admin/products/${form.dataset.productId}/integration`), {
      method: "PATCH",
      headers: adminHeaders(),
      body: JSON.stringify({ shopifyVariantId: form.elements.shopifyVariantId.value })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to save product mapping.");
    await loadIntegrations();
  } catch (error) {
    window.alert(error.message);
  }
});

function showPaymentReturnStatus() {
  const payment = new URLSearchParams(window.location.search).get("payment");
  if (!payment) return;
  if (payment === "success") {
    cart.clear();
    renderCart();
    checkoutForm.hidden = true;
    cartSummary.hidden = true;
    emptyCart.hidden = true;
  }
  orderSuccess.hidden = false;
  confirmationText.textContent = payment === "success"
    ? "Your payment has been submitted securely. Your order status will update once Stripe confirms payment."
    : "Payment was cancelled. No fulfilled order has been placed.";
  openCart();
}

loadProducts();
renderCart();
setBillingFields(false);
activeCustomerRestorePromise = restoreActiveCustomer();
showPaymentReturnStatus();
