import type { Passage } from "../types/api";

export function SourceList({ sources, openSource }: { sources: Passage[]; openSource: (source: Passage) => void }) {
  if (sources.length === 0) return null;
  return (
    <section className="sources" aria-label="Sources documentaires">
      <h3>Sources</h3>
      {sources.map((source, index) => (
        <button key={source.id} type="button" onClick={() => openSource(source)}>
          <span>[{index + 1}] {source.section} <span aria-hidden="true">↗</span></span>
          <small>{source.file}</small>
        </button>
      ))}
    </section>
  );
}
