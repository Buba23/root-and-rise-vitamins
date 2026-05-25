# Root & Rise Wellness Store

Database-backed ecommerce storefront for vitamins and supplements, prepared for Stripe payments and Supliful dropship fulfillment through Shopify.

## Run The Store

From this folder:

```powershell
python server.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

If the required Python packages are not already installed:

```powershell
python -m pip install -r requirements.txt
```

## Stored Data

The application creates `data/wellness_store.db`, a SQLite database containing:

- `products`: the seeded 20-product catalog and inventory counts
- `customers`: customer contact, home address, and optional billing address records
- `customer_checkins`: check-in history
- `orders`: submitted customer orders and totals
- `order_items`: the products and quantities included in each order

The backend calculates checkout totals from database product prices. Orders begin in `awaiting_payment`; inventory is reduced and fulfillment begins only after a verified Stripe payment event.

## Stripe Payments

For local setup, copy `.env.example` to `.env`, then enter your Stripe secret test key in `.env`. The `.env` file is private and ignored by source control.

```powershell
Copy-Item .env.example .env
notepad .env
python server.py
```

This hosted Stripe Checkout integration uses `STRIPE_SECRET_KEY`; the publishable key is not required in browser code. `STRIPE_WEBHOOK_SECRET` is different from the Stripe API secret key. For local webhook testing with the Stripe CLI:

```powershell
stripe listen --forward-to http://127.0.0.1:8000/api/webhooks/stripe
```

Use the webhook signing secret printed by the Stripe CLI as `STRIPE_WEBHOOK_SECRET` in `.env`, then restart the server.

## Supliful Fulfillment

Supliful's custom storefront workflow uses Shopify as the fulfillment backend. Set up a Shopify store connected to Supliful, publish the products from Supliful to Shopify, enable automatic fulfillment for paid orders, and create a Shopify custom app with the needed Admin API scopes.

Enter the Shopify configuration in the private `.env` file using the provided placeholders.

Sign in to the application administrator dashboard and open `Integrations`. Map each Root & Rise product to its Supliful-published Shopify ProductVariant GID, such as `gid://shopify/ProductVariant/12345678`.

When Stripe confirms payment, the backend creates a paid Shopify order with the shipping contact details and mapped variants. Shopify then routes eligible products to Supliful for fulfillment.

## Deploy At vitamins.bestproducts4u.net

The project includes `render.yaml` for a Render web service with persistent database storage. It is configured to use:

```text
https://vitamins.bestproducts4u.net
```

Deploy the service on Render from a Git repository containing this folder. In Render, enter the private environment variable values for `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and later the Shopify/Supliful settings. Do not upload the local `.env` file.

After Render supplies the service address, add `vitamins.bestproducts4u.net` as its custom domain. In Hostinger DNS, create or change the `CNAME` record for `vitamins` so it points to the Render `onrender.com` address shown for the service. Render will issue HTTPS automatically after domain verification.

Once the custom domain is live, create the Stripe webhook destination:

```text
https://vitamins.bestproducts4u.net/api/webhooks/stripe
```

Listen for `checkout.session.completed`, `checkout.session.async_payment_succeeded`, and `checkout.session.async_payment_failed`, then add the endpoint signing secret to Render as `STRIPE_WEBHOOK_SECRET`.

## Before Production

Payment and Shopify tokens stay on the server and are never sent to the browser. Production deployment still needs secure customer/admin authentication, encrypted personal-data storage, Shopify webhook handling for shipping status updates, address validation, tax configuration, and a hosted HTTPS deployment.
