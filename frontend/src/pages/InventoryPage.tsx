import { useEffect, useState } from "react";
import { formatMoney } from "../components/PurchaseRecommendation";
import { loadProducts } from "../services/api";
import type { Product } from "../types/api";

export function InventoryPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [search, setSearch] = useState("");
  const [onlyLowStock, setOnlyLowStock] = useState(false);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    const controller = new AbortController();
    loadProducts(controller.signal).then((items) => {
      setProducts(items);
      setStatus("ready");
    }).catch(() => {
      if (!controller.signal.aborted) setStatus("error");
    });
    return () => controller.abort();
  }, []);

  const query = search.trim().toLocaleLowerCase("fr");
  const lowStock = products.filter((product) => product.available < product.alert_threshold);
  const filtered = (onlyLowStock ? lowStock : products).filter((product) =>
    `${product.sku} ${product.name}`.toLocaleLowerCase("fr").includes(query));

  return (
    <main className="workspace-page">
      <header className="page-heading"><h1>Inventaire</h1><p className="muted">Repérez les produits sous leur seuil d’alerte et consultez les quantités disponibles.</p></header>
      {status === "ready" && (
        <div className="inventory-summary" aria-label="Filtres d’inventaire">
          <button type="button" aria-pressed={!onlyLowStock} onClick={() => setOnlyLowStock(false)}>
            <span>Tous les produits</span><strong>{products.length}</strong>
          </button>
          <button type="button" aria-pressed={onlyLowStock} onClick={() => setOnlyLowStock(true)}>
            <span>Sous le seuil d’alerte</span><strong>{lowStock.length}</strong>
          </button>
        </div>
      )}
      <div className="table-panel">
        <div className="table-toolbar">
          <label className="visually-hidden" htmlFor="product-search">Rechercher un produit</label>
          <input id="product-search" type="search" placeholder="Rechercher un produit ou une référence"
            value={search} onChange={(event) => setSearch(event.target.value)} />
          {status === "ready" && <span className="muted" role="status">{filtered.length} résultat{filtered.length === 1 ? "" : "s"}</span>}
        </div>
        {status === "loading" && <p className="notice" role="status">Chargement de l’inventaire…</p>}
        {status === "error" && <p className="notice error" role="alert">L’inventaire est indisponible. Vérifiez le backend.</p>}
        {status === "ready" && filtered.length === 0 && <p className="notice">Aucun produit trouvé.</p>}
        {filtered.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead><tr><th>Produit</th><th>Disponible</th><th>Seuil</th><th>Cible</th><th>En commande</th><th>Prix unitaire</th></tr></thead>
              <tbody>{filtered.map((product) => (
                <tr key={product.sku}>
                  <th scope="row"><strong>{product.name}</strong><small>{product.sku}</small></th>
                  <td><strong className="stock-quantity">{product.available}</strong>
                    <span className={product.available < product.alert_threshold ? "stock-low" : "stock-ok"}>
                      {product.available < product.alert_threshold ? "Sous le seuil" : "Stock suffisant"}
                    </span>
                  </td>
                  <td>{product.alert_threshold}</td><td>{product.target_stock}</td><td>{product.incoming}</td><td>{formatMoney(product.unit_price_ariary)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
        {filtered.length > 0 && <ul className="product-cards">
          {filtered.map((product) => (
            <li key={product.sku}>
              <div className="product-card-heading">
                <div><strong>{product.name}</strong><small>{product.sku}</small></div>
                <span className={product.available < product.alert_threshold ? "stock-low" : "stock-ok"}>
                  {product.available < product.alert_threshold ? "Sous le seuil" : "Stock suffisant"}
                </span>
              </div>
              <dl>
                <div><dt>Disponible</dt><dd>{product.available}</dd></div>
                <div><dt>Seuil d’alerte</dt><dd>{product.alert_threshold}</dd></div>
                <div><dt>Stock cible</dt><dd>{product.target_stock}</dd></div>
                <div><dt>En commande</dt><dd>{product.incoming}</dd></div>
                <div><dt>Prix unitaire</dt><dd>{formatMoney(product.unit_price_ariary)}</dd></div>
              </dl>
            </li>
          ))}
        </ul>}
      </div>
    </main>
  );
}
