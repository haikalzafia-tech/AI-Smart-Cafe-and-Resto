"use client";

import { useCallback, useRef, type PointerEvent } from "react";

/**
 * Efek kartu 3D Treehouse: kartu miring mengikuti kursor + kilau cahaya.
 * Dipakai oleh SEMUA kartu yang bisa diklik di halaman pelanggan supaya gerakannya sama.
 *
 * Cara pakai:
 *   const tilt = useKartu3D<HTMLDivElement>();
 *   <div className="kartu-3d-wadah">
 *     <div {...tilt} className="kartu kartu-3d">
 *       <div className="lapisan-depan relative">... <Kilau /></div>
 *       <div className="lapisan-tengah">...</div>
 *     </div>
 *   </div>
 *
 * Hanya aktif untuk mouse (bukan sentuhan) dan mati kalau pengguna memilih "kurangi animasi".
 */
export function useKartu3D<T extends HTMLElement>() {
  const ref = useRef<T>(null);

  const onPointerMove = useCallback((e: PointerEvent<T>) => {
    const el = ref.current;
    if (!el || e.pointerType !== "mouse" || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const b = el.getBoundingClientRect();
    const x = (e.clientX - b.left) / b.width;
    const y = (e.clientY - b.top) / b.height;
    el.style.setProperty("--ry", `${(x - 0.5) * 16}deg`);
    el.style.setProperty("--rx", `${(0.5 - y) * 14}deg`);
    el.style.setProperty("--gx", `${x * 100}%`);
    el.style.setProperty("--gy", `${y * 100}%`);
    el.style.setProperty("--kilau", "1");
  }, []);

  const onPointerLeave = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    el.style.setProperty("--ry", "0deg");
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--kilau", "0");
  }, []);

  return { ref, onPointerMove, onPointerLeave };
}

/** Lapisan kilau cahaya. Taruh di dalam elemen ber-`position: relative` (biasanya foto). */
export function Kilau() {
  return <span aria-hidden="true" className="kilau" />;
}
