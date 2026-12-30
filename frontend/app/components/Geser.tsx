"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

/** Baris yang bisa digeser ke samping (carousel menu & chip filter).
 *  Tepi memudar menandakan masih ada isi; di laptop muncul tombol panah kiri/kanan. */
export default function Geser({
  children,
  label,
  className = "",
  luar = "",
  pad = 0,
  panah = true,
}: {
  children: ReactNode;
  label: string;
  className?: string;
  luar?: string;
  pad?: number;
  panah?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [kiri, setKiri] = useState(false);
  const [kanan, setKanan] = useState(false);

  const cek = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    setKiri(el.scrollLeft > 4);
    setKanan(el.scrollLeft + el.clientWidth < el.scrollWidth - 4);
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    cek();
    const ro = new ResizeObserver(cek);
    ro.observe(el);
    Array.from(el.children).forEach((c) => ro.observe(c));
    el.addEventListener("scroll", cek, { passive: true });
    return () => {
      ro.disconnect();
      el.removeEventListener("scroll", cek);
    };
  }, [cek, children]);

  const geser = (arah: 1 | -1) => {
    const el = ref.current;
    if (!el) return;
    const halus = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollBy({ left: arah * el.clientWidth * 0.8, behavior: halus ? "smooth" : "auto" });
  };

  return (
    <div className={`relative min-w-0 ${luar}`}>
      <div
        ref={ref}
        role="group"
        aria-label={label}
        data-kiri={kiri ? 1 : 0}
        data-kanan={kanan ? 1 : 0}
        style={pad ? ({ "--geser-pad": `${pad}px` } as React.CSSProperties) : undefined}
        className={`geser ${className}`}
      >
        {children}
      </div>
      {panah && kiri && (
        <button type="button" className="tombol-geser left-1" onClick={() => geser(-1)} aria-label={`Geser ${label} ke kiri`}>
          <Panah arah="kiri" />
        </button>
      )}
      {panah && kanan && (
        <button type="button" className="tombol-geser right-1" onClick={() => geser(1)} aria-label={`Geser ${label} ke kanan`}>
          <Panah arah="kanan" />
        </button>
      )}
    </div>
  );
}

function Panah({ arah }: { arah: "kiri" | "kanan" }) {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <path d={arah === "kiri" ? "M15 18l-6-6 6-6" : "M9 6l6 6-6 6"} />
    </svg>
  );
}
