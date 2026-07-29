# Diagrams

The primary diagrams are embedded (as Mermaid) directly in
[`../ARCHITECTURE.md`](../ARCHITECTURE.md). The `.mmd` files here are standalone sources you
can render with the Mermaid CLI or [mermaid.live](https://mermaid.live):

```bash
npx @mermaid-js/mermaid-cli -i container.mmd -o container.svg
```

- `container.mmd` — container view: Browser ⇄ Storefront BFF (FastAPI) ⇄ OneMobile backend.
- `order-saga-sequence.mmd` — placing an order and polling its status through the Saga
  (happy path + decline/compensation).
- `checkout-flow.mmd` — the customer journey from Home to a settled order.
