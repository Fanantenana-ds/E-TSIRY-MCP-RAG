import type { Calculation } from "../types/api";

const number = new Intl.NumberFormat("fr-FR");
export const formatMoney = (value: number) => `${number.format(value)} Ar`;

export function PurchaseRecommendation({ calculation }: { calculation: Calculation }) {
  return (
    <dl className="recommendation">
      <div><dt>Quantité</dt><dd>{number.format(calculation.units_to_buy)}</dd></div>
      <div><dt>Total estimé</dt><dd>{formatMoney(calculation.total_ariary)}</dd></div>
      {calculation.budget_remaining_ariary !== null && (
        <div><dt>Budget restant</dt><dd>{formatMoney(calculation.budget_remaining_ariary)}</dd></div>
      )}
    </dl>
  );
}
