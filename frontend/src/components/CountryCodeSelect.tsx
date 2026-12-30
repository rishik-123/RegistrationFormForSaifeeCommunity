import { ChevronDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export interface CountryOption {
  code: string;
  iso: string;
  name: string;
}

export const COUNTRY_OPTIONS: CountryOption[] = [
  { code: "+91", iso: "in", name: "India" },
  { code: "+971", iso: "ae", name: "UAE" },
  { code: "+965", iso: "kw", name: "Kuwait" },
  { code: "+968", iso: "om", name: "Oman" },
  { code: "+974", iso: "qa", name: "Qatar" },
  { code: "+966", iso: "sa", name: "Saudi Arabia" },
  { code: "+973", iso: "bh", name: "Bahrain" },
  { code: "+44", iso: "gb", name: "UK" },
  { code: "+1", iso: "us", name: "USA" },
  { code: "+65", iso: "sg", name: "Singapore" },
  { code: "+61", iso: "au", name: "Australia" },
];

interface Props {
  value: string;
  onChange: (code: string) => void;
  ariaLabel: string;
}

export function CountryCodeSelect({ value, onChange, ariaLabel }: Props) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const selected = COUNTRY_OPTIONS.find((c) => c.code === value) || COUNTRY_OPTIONS[0];

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
    <div ref={containerRef} style={{ position: "relative", flexShrink: 0 }}>
      <button
        type="button"
        aria-label={ariaLabel}
        aria-expanded={open}
        className="country-code-select"
        style={{
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.4rem",
          width: "108px",
          height: "100%",
          cursor: "pointer",
        }}
        onClick={() => setOpen((prev) => !prev)}
      >
        <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
          <img
            src={`https://flagcdn.com/w40/${selected.iso}.png`}
            alt={selected.name}
            width={20}
            height={14}
            style={{ objectFit: "cover", borderRadius: "2px", border: "1px solid var(--border-warm)" }}
          />
          <span>{selected.code}</span>
        </span>
        <ChevronDown size={14} color="var(--brown-muted)" />
      </button>

      {open && (
        <div
          role="listbox"
          style={{
            position: "absolute",
            top: "calc(100% + 4px)",
            left: 0,
            zIndex: 50,
            width: "215px",
            maxHeight: "240px",
            overflowY: "auto",
            background: "var(--bg-paper)",
            border: "1px solid var(--border-strong)",
            borderRadius: "10px",
            boxShadow: "var(--shadow-soft)",
            padding: "0.3rem",
          }}
        >
          {COUNTRY_OPTIONS.map((c) => (
            <button
              key={c.iso}
              type="button"
              role="option"
              aria-selected={c.code === selected.code}
              onClick={() => {
                onChange(c.code);
                setOpen(false);
              }}
              style={{
                width: "100%",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "0.5rem",
                padding: "0.48rem 0.6rem",
                border: "none",
                borderRadius: "7px",
                background: c.code === selected.code ? "var(--bg-beige)" : "transparent",
                color: "var(--brown-deep)",
                fontFamily: "inherit",
                fontSize: "0.86rem",
                cursor: "pointer",
                textAlign: "left",
              }}
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem" }}>
                <img
                  src={`https://flagcdn.com/w40/${c.iso}.png`}
                  alt={c.name}
                  width={20}
                  height={14}
                  style={{ objectFit: "cover", borderRadius: "2px", border: "1px solid var(--border-warm)" }}
                />
                <span>{c.name}</span>
              </span>
              <strong style={{ fontSize: "0.82rem", color: "var(--brown-muted)" }}>{c.code}</strong>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
