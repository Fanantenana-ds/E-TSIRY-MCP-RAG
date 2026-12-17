import { useEffect, useState } from "react";
import { FaBoxesStacked, FaTriangleExclamation, FaCoins, FaTruck, FaFileArrowUp, FaDownload, FaMagnifyingGlass, FaXmark } from "react-icons/fa6";
import { formatMoney } from "../components/PurchaseRecommendation";
import { loadProducts } from "../services/api";
import type { Product } from "../types/api";

export function InventoryPage() {
  const [selected, setSelected] = useState<Product>();
  const [sort, setSort] = useState("name");
  const [products, setProducts] = useState<Product[]>([]);
  const [search, setSearch] = useState("");
  const [onlyLowStock, setOnlyLowStock] = useState(false);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let controller: AbortController | undefined;
    const refresh = () => {
      controller?.abort();
      controller = new AbortController();
      setStatus("loading");
      loadProducts(controller.signal).then((items) => {
        setProducts(items);
        setStatus("ready");
      }).catch(() => {
        if (!controller?.signal.aborted) setStatus("error");
      });
    };
    refresh();
    window.addEventListener("tahiry-inventory-updated", refresh);
    return () => { controller?.abort(); window.removeEventListener("tahiry-inventory-updated", refresh); };
  }, []);

  useEffect(() => {
    if (!selected) return;
    const previous = document.activeElement as HTMLElement | null;
    const dialog = document.querySelector<HTMLDialogElement>("#product-dialog");
    dialog?.showModal();
    return () => { dialog?.close(); previous?.focus(); };
  }, [selected]);

  const query = search.trim().toLocaleLowerCase("fr");
  const lowStock = products.filter((product) => product.available < product.alert_threshold);
  const filtered = (onlyLowStock ? lowStock : products).filter((product) =>
    `${product.sku} ${product.name}`.toLocaleLowerCase("fr").includes(query)).sort((a, b) => sort === "stock" ? a.available - b.available : a.name.localeCompare(b.name, "fr"));

    const value = products.reduce((sum, p) => sum + p.available * p.unit_price_ariary, 0);
  const incoming = products.reduce((sum, p) => sum + p.incoming, 0);
  function exportCsv() {
    const keys: (keyof Product)[] = ["sku", "name", "available", "alert_threshold", "target_stock", "incoming", "unit_price_ariary"];
    const cell = (value: string | number) => '"' + String(value).replace(/^[=+@-]/, "'$&").replaceAll('"', '""') + '"';
    const csv = [keys.join(";"), ...filtered.map(p => keys.map(k => cell(p[k])).join(";"))].join("\r\n");
    const url = URL.createObjectURL(new Blob(["\ufeff" + csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = "inventaire-tahiry.csv"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <main className="workspace-page inventory-page">
      <header className="page-heading"><div><span className="eyebrow">Pilotage des approvisionnements</span><h1>Votre stock, en un regard.</h1><p className="muted">Suivez les disponibilités et repérez les produits à réapprovisionner.</p></div>
        <button className="primary-button" type="button" onClick={() => window.dispatchEvent(new CustomEvent("tahiry-navigate", { detail: "documents" }))}><FaFileArrowUp /> Importer depuis un document</button>
      </header>
      <div className="metrics-grid inventory-metrics">
        <button type="button" className="metric-card" aria-pressed={!onlyLowStock} onClick={() => setOnlyLowStock(false)}><FaBoxesStacked /><span>Références suivies</span><strong>{status === "ready" ? products.length : "—"}</strong><small>Catalogue de l’entreprise</small></button>
        <button type="button" className="metric-card warning-metric" aria-pressed={onlyLowStock} onClick={() => setOnlyLowStock(true)}><FaTriangleExclamation /><span>À réapprovisionner</span><strong>{status === "ready" ? lowStock.length : "—"}</strong><small>Sous le seuil d’alerte</small></button>
        <div className="metric-card"><FaCoins /><span>Valeur du stock disponible</span><strong>{status === "ready" ? formatMoney(value) : "—"}</strong><small>Aux prix unitaires d’achat</small></div>
        <div className="metric-card"><FaTruck /><span>Unités en commande</span><strong>{status === "ready" ? incoming : "—"}</strong><small>À recevoir</small></div>
      </div>
      {status === "ready" && lowStock.length > 0 && <div className="stock-attention"><FaTriangleExclamation /><div><strong>{lowStock.length} références nécessitent votre attention</strong><p>Consultez le stock cible et les commandes en cours avant de préparer un achat.</p></div><button type="button" className="text-action" onClick={() => setOnlyLowStock(true)}>Voir les produits →</button></div>}
      <div className="inventory-section-heading"><div><h2>Catalogue des produits</h2><p className="muted">Les données affichées sont celles consultées par les outils MCP.</p></div><button type="button" className="secondary-button" disabled={!filtered.length} onClick={exportCsv}><FaDownload /> Exporter la sélection</button></div>
      <div className="table-panel">
        <div className="table-toolbar">
          <label className="search-field" htmlFor="product-search"><FaMagnifyingGlass /><span className="visually-hidden">Rechercher un produit</span>
          <input id="product-search" type="search" placeholder="Rechercher un produit ou une référence"
            value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          <select aria-label="Filtrer le stock" value={onlyLowStock ? "low" : "all"} onChange={event => setOnlyLowStock(event.target.value === "low")}><option value="all">Tous les statuts</option><option value="low">À réapprovisionner</option></select>
          <select aria-label="Trier les produits" value={sort} onChange={event => setSort(event.target.value)}><option value="name">Nom du produit</option><option value="stock">Stock croissant</option></select>
          {status === "ready" && <span className="muted" role="status">{filtered.length} résultat{filtered.length === 1 ? "" : "s"}</span>}
        </div>
        {status === "loading" && <p className="notice" role="status">Chargement de l’inventaire…</p>}
        {status === "error" && <p className="notice error" role="alert">L’inventaire est indisponible. Vérifiez le backend.</p>}
        {status === "ready" && filtered.length === 0 && <p className="notice">Aucun produit trouvé.</p>}
        {filtered.length > 0 && (
          <div className="table-scroll">
            <table>
              <thead><tr><th>Produit</th><th>Disponible</th><th>Seuil</th><th>Cible</th><th>En commande</th><th>Prix unitaire</th><th>Couverture / cible</th><th><span className="visually-hidden">Actions</span></th></tr></thead>
              <tbody>{filtered.map((product) => (
                <tr key={product.sku}>
                  <th scope="row"><strong>{product.name}</strong><small>{product.sku}</small></th>
                  <td><strong className="stock-quantity">{product.available}</strong>
                    <span className={product.available < product.alert_threshold ? "stock-low" : "stock-ok"}>
                      {product.available < product.alert_threshold ? "Sous le seuil" : "Stock suffisant"}
                    </span>
                  </td>
                  <td>{product.alert_threshold}</td><td>{product.target_stock}</td><td>{product.incoming}</td><td>{formatMoney(product.unit_price_ariary)}</td><td><div className="stock-meter"><progress max={Math.max(1, product.target_stock)} value={product.available} aria-label={`Stock de ${product.name} par rapport à la cible`} /><small>{product.available} / {product.target_stock} unités</small></div></td><td><button type="button" className="text-action" onClick={() => setSelected(product)}>Détails ↗</button></td>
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
              </dl><button type="button" className="secondary-button" onClick={() => setSelected(product)}>Voir les détails</button>
            </li>
          ))}
        </ul>}
      </div>
      {selected && <dialog id="product-dialog" className="product-dialog" onCancel={() => setSelected(undefined)}>
        <button type="button" className="secondary-button dialog-close" onClick={() => setSelected(undefined)}><FaXmark /> Fermer</button>
        <span className="eyebrow">Fiche produit · {selected.sku}</span><h2>{selected.name}</h2>
        <div className="product-detail-grid"><div><span>Disponible</span><strong>{selected.available}</strong></div><div><span>Seuil d’alerte</span><strong>{selected.alert_threshold}</strong></div><div><span>Stock cible</span><strong>{selected.target_stock}</strong></div><div><span>En commande</span><strong>{selected.incoming}</strong></div></div>
        <p>Prix unitaire : <strong>{formatMoney(selected.unit_price_ariary)}</strong></p>
        <p className="notice">{selected.available < selected.alert_threshold ? `Quantité à prévoir : ${Math.max(0, selected.target_stock - selected.available - selected.incoming)} unités, avant vérification du budget et des règles d’achat.` : "Le stock disponible est au-dessus du seuil d’alerte ou égal à celui-ci."}</p>
      </dialog>}
    </main>
  );
}
