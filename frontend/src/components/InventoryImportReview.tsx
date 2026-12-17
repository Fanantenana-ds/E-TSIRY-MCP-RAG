import { useEffect, useState } from "react";
import { confirmInventoryImport, previewInventoryImport } from "../services/api";
import type { ImportPreview } from "../services/api";
import { formatMoney } from "./PurchaseRecommendation";

export function InventoryImportReview({ documentId, onClose }: { documentId: string; onClose: () => void }) {
  const [preview, setPreview] = useState<ImportPreview>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  useEffect(() => {
    let mounted = true;
    previewInventoryImport(documentId).then(value => { if (mounted) setPreview(value); })
      .catch(cause => { if (mounted) setError(cause.message); });
    return () => { mounted = false; };
  }, [documentId]);
  async function confirm() {
    if (!preview) return;
    setBusy(true); setError("");
    try {
      await confirmInventoryImport(preview);
      window.dispatchEvent(new CustomEvent("tahiry-inventory-updated"));
      setDone(true);
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Échec de la validation."); }
    finally { setBusy(false); }
  }
  return <section className="import-review">
    <span className="eyebrow">Validation de l’inventaire</span>
    <h2>{done ? "Inventaire mis à jour" : "Vérifiez les produits détectés"}</h2>
    <p className="muted">{preview?.filename ?? "Analyse des colonnes du document…"}</p>
    {error && <p className="notice error" role="alert">{error}</p>}
    {preview && !done && <>
      <p>{preview.rows.length} produits reconnus. Les références existantes seront mises à jour. Les autres produits seront conservés.</p>
      {preview.errors.map((message, index) => <p className="notice error" key={index}>{message}</p>)}
      <div className="preview-scroll"><table><thead><tr><th>Produit / source</th><th>Opération</th><th>Stock</th><th>Seuil / cible</th><th>En commande</th><th>Prix (Ar)</th></tr></thead>
        <tbody>{preview.rows.map(({ product: p, before, source }) => <tr key={p.sku}>
          <th>{p.name}<small>{p.sku} · {source}</small></th><td>{before ? "Mise à jour" : "Nouveau"}</td>
          <td>{before && `${before.available} → `}{p.available}</td><td>{p.alert_threshold} / {p.target_stock}</td><td>{p.incoming}</td><td>{formatMoney(p.unit_price_ariary)}</td>
        </tr>)}</tbody></table></div>
      <details><summary>Voir toutes les modifications et les colonnes reconnues</summary>
        <pre>{JSON.stringify({ colonnes: preview.columns, modifications: preview.rows }, null, 2)}</pre>
      </details>
      <div className="document-index-actions"><button type="button" className="primary-button" disabled={busy || !!preview.errors.length || !preview.rows.length} onClick={() => void confirm()}>{busy ? "Application…" : "Valider et mettre à jour l’inventaire"}</button>
        <button type="button" className="secondary-button" disabled={busy} onClick={onClose}>Annuler</button></div>
    </>}
    {done && <p className="notice document-index-success" role="status">Les {preview?.rows.length} produits sont enregistrés. Les prochaines lectures MCP utiliseront cet inventaire.</p>}
    {(done || (!preview && error)) && <button type="button" className="secondary-button" onClick={onClose}>Fermer</button>}
  </section>;
}
