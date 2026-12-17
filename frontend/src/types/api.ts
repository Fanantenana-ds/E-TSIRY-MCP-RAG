export interface Passage {
  id: string;
  file: string;
  section: string;
  text: string;
}

export interface Document {
  id: string;
  title: string;
  file: string;
  passages: Passage[];
}

export interface IndexStatus {
  indexed_passages: number;
  updated_at: string | null;
  documents: Record<string, boolean>;
}

export interface Product {
  sku: string;
  name: string;
  available: number;
  alert_threshold: number;
  target_stock: number;
  incoming: number;
  unit_price_ariary: number;
}

export interface Calculation {
  units_to_buy: number;
  total_ariary: number;
  budget_remaining_ariary: number | null;
}

export interface ToolCall {
  tool: string;
  channel: "RAG" | "MCP";
  status: "success" | "error";
  duration_ms: number;
  passage_ids: string[];
}

export interface ChatResponse {
  answer: string;
  sources: Passage[];
  route: "RAG" | "MCP" | "HYBRIDE" | "AUCUN";
  calls: ToolCall[];
  calculation: Calculation | null;
}

export type TraceEntry = ToolCall | {
  tool: string;
  channel: ToolCall["channel"];
  status: "running";
};

export type ChatProgress =
  | { event: "stage"; data: { label: string } }
  | { event: "delta"; data: { text: string } }
  | { event: "tool_started"; data: { index: number; tool: string; channel: ToolCall["channel"] } }
  | { event: "tool_completed"; data: { index: number; call: ToolCall } };
