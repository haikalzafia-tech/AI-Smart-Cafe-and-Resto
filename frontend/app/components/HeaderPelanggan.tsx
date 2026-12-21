"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useMeja } from "./WajibScan";
import { useKeranjang } from "./Keranjang";

/** Header yang sama untuk semua halaman pelanggan (P2 heuristik 4: konsistensi).
 *  Kiri: tombol kembali, tengah: judul halaman, kanan: nomor meja + jumlah isi keranjang. */
export default function HeaderPelanggan({
  judul,
  kembali,
  children,
}: {
  judul: string;
  kembali: { href: string; label: string };
  children?: ReactNode;
}) {
  const sesi = useMeja();
  const keranjang = useKeranjang();

  return (
    <header className="sticky top-0 z-30 border-b border-garis-muda bg-white/95 backdrop-blur">
      <div className="mx-auto grid max-w-[1100px] grid-cols-[1fr_auto_1fr] items-center gap-2 px-4 py-2 sm:px-6">
        <Link href={kembali.href} className="tombol tombol-hantu tombol-kecil w-fit justify-self-start">
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M19 12H5M11 18l-6-6 6-6" />
          </svg>
          {kembali.label}
        </Link>
        <h1 className="font-judul text-xl font-bold text-secondary">{judul}</h1>
        <Link
          href="/keranjang"
          aria-label={`Meja ${sesi?.nomor ?? ""}, keranjang berisi ${keranjang.jumlah} item`}
          className="tombol tombol-garis tombol-kecil relative justify-self-end"
        >
          Meja {sesi?.nomor}
          {keranjang.jumlah > 0 && (
            <span
              key={keranjang.jumlah}
              className="absolute -right-2 -top-2 grid h-5 min-w-5 animate-pop place-items-center rounded-full bg-primary px-1 text-xs font-bold text-white"
            >
              {keranjang.jumlah}
            </span>
          )}
        </Link>
      </div>
      {children}
    </header>
  );
}
