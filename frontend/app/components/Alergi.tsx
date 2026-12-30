"use client";

import { useEffect, useState } from "react";
import { ALERGEN, alergiSaya, dengarAlergi, labelAlergen, simpanAlergi } from "../lib/menu";

/** Alergi tamu yang tersimpan di browser ini; ikut berubah di semua komponen saat diganti. */
export function useAlergi(): string[] {
  const [alergi, setAlergi] = useState<string[]>([]);
  useEffect(() => {
    const baca = () => setAlergi(alergiSaya());
    baca();
    return dengarAlergi(baca);
  }, []);
  return alergi;
}

/** Pemilih alergi di halaman menu (P10: keamanan alergi). */
export default function PilihAlergi({ tersembunyi }: { tersembunyi: number }) {
  const alergi = useAlergi();
  const [buka, setBuka] = useState(false);

  const ubah = (id: string) =>
    simpanAlergi(alergi.includes(id) ? alergi.filter((a) => a !== id) : [...alergi, id]);

  return (
    <div className="relative shrink-0">
      <button type="button" className="chip" aria-expanded={buka} aria-pressed={alergi.length > 0} onClick={() => setBuka((b) => !b)}>
        {alergi.length ? `Alergi: ${alergi.map(labelAlergen).join(", ")}` : "Punya alergi?"}
      </button>
      {buka && (
        <div className="absolute right-0 top-full z-40 mt-2 w-[min(calc(100vw-2rem),380px)] animate-fade-up rounded-kartu border border-garis-muda bg-white p-3 shadow-lg">
          <p className="text-sm font-medium text-teks">Sembunyikan menu yang mengandung:</p>
          <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Pilih alergi">
            {ALERGEN.map((a) => (
              <button key={a.id} type="button" className="chip" aria-pressed={alergi.includes(a.id)} onClick={() => ubah(a.id)}>
                {a.label}
              </button>
            ))}
          </div>
          <p className="mt-2 text-xs text-teks-lemah">
            {alergi.length > 0 && `${tersembunyi} menu disembunyikan. `}
            Data alergen dideteksi otomatis dari nama dan deskripsi menu. Tetap konfirmasi ke pelayan sebelum memesan.
          </p>
        </div>
      )}
    </div>
  );
}
