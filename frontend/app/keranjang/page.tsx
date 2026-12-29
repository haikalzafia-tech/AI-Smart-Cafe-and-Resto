"use client";

import Link from "next/link";
import { useKeranjang } from "../components/Keranjang";
import { rupiah } from "../lib/menu";
import HeaderPelanggan from "../components/HeaderPelanggan";

export default function HalamanKeranjang() {
  const { items, jumlah, total, ubahJumlah, hapus, kosongkan } = useKeranjang();

  return (
    <div className="min-h-screen bg-krem text-teks">
      <HeaderPelanggan judul="Keranjang" kembali={{ href: "/menu", label: "Menu" }} />

      <main className="mx-auto max-w-[720px] px-4 pb-40 pt-6 sm:px-6">
        {items.length === 0 ? (
          <div className="kartu mt-10 p-8 text-center">
            <h2 className="judul-bagian">Keranjangmu masih kosong</h2>
            <p className="mt-2 text-sm text-teks-lemah">Pilih menu dulu, lalu tekan tombol + untuk menambahkannya ke sini.</p>
            <Link
              href="/menu"
              className="tombol tombol-utama mt-5"
            >
              Lihat menu
            </Link>
          </div>
        ) : (
          <>
            <ul className="space-y-4">
              {items.map((x) => (
                <li key={x.kunci} className="kartu flex gap-3 p-3">
                  <div className="h-20 w-20 shrink-0 overflow-hidden rounded-tombol bg-primary-muda">
                    {x.foto && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={x.foto} alt="" className="h-full w-full object-cover" />
                    )}
                  </div>
                  <div className="flex min-w-0 flex-1 flex-col">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="font-semibold leading-snug">{x.nama}</p>
                        {x.varian && <p className="text-sm text-teks-lemah">{x.varian}</p>}
                        {x.catatan && <p className="mt-0.5 text-sm italic text-teks-lemah">Catatan: {x.catatan}</p>}
                      </div>
                      <button
                        type="button"
                        onClick={() => hapus(x.kunci)}
                        aria-label={`Hapus ${x.nama}`}
                        className="tombol tombol-teks-bahaya tombol-kecil shrink-0"
                      >
                        Hapus
                      </button>
                    </div>
                    <div className="mt-auto flex items-center justify-between pt-2">
                      <div className="flex items-center rounded-tombol border border-garis bg-white">
                        <button type="button" onClick={() => ubahJumlah(x.kunci, x.jumlah - 1)} aria-label={`Kurangi ${x.nama}`} className="tombol tombol-hantu tombol-ikon text-lg">−</button>
                        <span className="w-6 text-center text-sm font-semibold">{x.jumlah}</span>
                        <button type="button" onClick={() => ubahJumlah(x.kunci, Math.min(50, x.jumlah + 1))} aria-label={`Tambah ${x.nama}`} className="tombol tombol-hantu tombol-ikon text-lg">+</button>
                      </div>
                      <span className="font-semibold text-primary-hover">{rupiah(x.harga * x.jumlah)}</span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>

            <button
              type="button"
              onClick={() => {
                if (confirm("Hapus semua isi keranjang?")) kosongkan();
              }}
              className="tombol tombol-teks-bahaya mt-4"
            >
              Kosongkan keranjang
            </button>
          </>
        )}
      </main>

      {items.length > 0 && (
        <div className="fixed inset-x-0 bottom-0 z-30 border-t border-garis-muda bg-white px-4 pb-5 pt-4 shadow-[0_-6px_16px_-10px_rgb(20_46_28/0.3)]">
          <div className="mx-auto max-w-[720px]">
            <div className="flex items-baseline justify-between">
              <span className="text-sm text-teks-lemah">Total ({jumlah} item)</span>
              <span className="font-judul text-2xl font-bold text-secondary">{rupiah(total)}</span>
            </div>
            <p className="mt-1 text-sm text-teks-lemah">Belum termasuk pajak dan service.</p>
            <p className="mt-2 rounded-tombol bg-primary-muda px-3 py-2 text-sm text-secondary">
              Pemesanan belum bisa langsung lewat web. Tunjukkan keranjang ini ke waiter atau panggil waiter terdekat untuk memesan.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
