import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";

import { DOC_ARTICLES } from "../lib/docs";
import { Icon } from "./icons";

export interface PaletteItem {
  label: string;
  to: string;
  kind: "Screen" | "Docs";
  detail?: string;
}

/** Sans accents ni majuscules, pour une recherche tolérante. */
function normalise(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();
}

/**
 * Recherche rapide (Ctrl+K) : écrans et articles de la documentation.
 * Flèches pour se déplacer, Entrée pour ouvrir, Échap pour fermer.
 */
export function CommandPalette({ screens, docsBase, onClose }: { screens: PaletteItem[]; docsBase: string | null; onClose: () => void }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  const items = useMemo(() => {
    const docs: PaletteItem[] = docsBase
      ? DOC_ARTICLES.map((a) => ({ label: a.title, to: `${docsBase}/docs/${a.slug}`, kind: "Docs", detail: a.summary }))
      : [];
    const all = [...screens, ...docs];
    const words = normalise(query).split(/\s+/).filter(Boolean);
    if (words.length === 0) return all;
    return all.filter((item) => {
      const text = normalise(`${item.label} ${item.detail ?? ""}`);
      return words.every((w) => text.includes(w));
    });
  }, [screens, docsBase, query]);

  useEffect(() => {
    input.current?.focus();
  }, []);

  useEffect(() => setActive(0), [query]);

  function open(item: PaletteItem | undefined) {
    if (!item) return;
    onClose();
    navigate(item.to);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => Math.min(i + 1, items.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => Math.max(i - 1, 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      open(items[active]);
    }
  }

  return (
    <div className="palette-backdrop" onMouseDown={onClose}>
      <div className="palette" role="dialog" aria-modal="true" aria-label="Search" onMouseDown={(e) => e.stopPropagation()} onKeyDown={onKeyDown}>
        <input
          ref={input}
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search screens and documentation…"
          aria-label="Search screens and documentation"
          role="combobox"
          aria-expanded="true"
          aria-controls="palette-results"
          aria-activedescendant={items[active] ? `palette-${active}` : undefined}
        />
        <ul id="palette-results" role="listbox" aria-label="Results">
          {items.length === 0 && <li aria-disabled="true">No result for “{query}”.</li>}
          {items.map((item, i) => (
            <li
              key={`${item.kind}-${item.to}`}
              id={`palette-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseEnter={() => setActive(i)}
              onClick={() => open(item)}
            >
              <Icon name={item.kind === "Docs" ? "docs" : "chevron"} />
              {item.label}
              <span className="kind">{item.kind}</span>
            </li>
          ))}
        </ul>
        <div className="foot" aria-hidden="true">
          <span>
            <kbd>↑</kbd> <kbd>↓</kbd> move
          </span>
          <span>
            <kbd>Enter</kbd> open
          </span>
          <span>
            <kbd>Esc</kbd> close
          </span>
        </div>
      </div>
    </div>
  );
}
