"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { API } from "../lib/api";
import { useMeja } from "../components/WajibScan";
import HeaderPelanggan from "../components/HeaderPelanggan";

const ARTI = ["", "Kurang sekali", "Kurang", "Biasa saja", "Bagus", "Luar biasa"];

export default function HalamanUlasan() {
  const sesi = useMeja();
  const [rating, setRating] = useState(0);
  const [komentar, setKomentar] = useState("");
  const [status, setStatus] = useState<"isi" | "mengirim" | "terkirim">("isi");
  const [error, setError] = useState("");

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    if (!rating) {
      setError("Pilih jumlah bintang dulu.");
      return;
    }
    setStatus("mengirim");
    setError("");
    try {
      const r = await fetch(`${API}/api/ulasan/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kode: sesi?.kode, rating, komentar }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail ?? "Ulasan gagal dikirim.");
      setStatus("terkirim");
    } catch (e) {
      const m = (e as Error).message;
      setError(m === "Failed to fetch" ? "Server tidak bisa dihubungi. Coba lagi sebentar." : m);
      setStatus("isi");
    }
  };

  return (
    <div className="min-h-screen bg-krem text-teks">
      <HeaderPelanggan judul="Ulasan" kembali={{ href: "/", label: "Beranda" }} />

      <main className="mx-auto max-w-[560px] px-4 py-8">
        <div className="kartu p-6 sm:p-8">
          {status === "terkirim" ? (
            <div className="text-center">
              <h2 className="judul-halaman">Terima kasih!</h2>
              <p className="mt-2 text-sm leading-relaxed text-teks-lemah">
                Ulasanmu sudah kami terima dan akan kami pakai untuk membuat Treehouse lebih baik lagi.
              </p>
              <Link
                href="/menu"
                className="tombol tombol-utama mt-6"
              >
                Kembali ke menu
              </Link>
            </div>
          ) : (
            <form onSubmit={kirim} className="space-y-6">
              <div>
                <h2 className="judul-bagian">Bagaimana pengalamanmu hari ini?</h2>
                <p className="mt-1 text-sm text-teks-lemah">Tanpa perlu daftar akun. Cukup pilih bintang dan tulis kesanmu.</p>
              </div>

              <fieldset>
                <legend className="sr-only">Rating</legend>
                <div className="flex justify-between gap-1 sm:justify-start sm:gap-3">
                  {[1, 2, 3, 4, 5].map((b) => (
                    <label key={b} className="cursor-pointer">
                      <input type="radio" name="rating" value={b} checked={rating === b} onChange={() => setRating(b)} className="peer sr-only" />
                      <span
                        aria-hidden="true"
                        className={`grid h-14 w-14 place-items-center rounded-tombol border text-3xl transition peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-highlight ${
                          b <= rating ? "border-highlight bg-highlight-muda text-highlight" : "border-garis-muda bg-white text-garis"
                        }`}
                      >
                        ★
                      </span>
                      <span className="sr-only">{b} bintang, {ARTI[b]}</span>
                    </label>
                  ))}
                </div>
                <p className="mt-2 h-5 text-sm font-medium text-teks-lemah" aria-live="polite">{ARTI[rating]}</p>
              </fieldset>

              <label className="label">
                Ceritakan sedikit (opsional)
                <textarea
                  value={komentar}
                  onChange={(e) => setKomentar(e.target.value.slice(0, 1000))}
                  rows={4}
                  placeholder="Contoh: pemandangannya bagus, tom yam-nya enak, tapi pesanan agak lama."
                  className="input mt-1.5 resize-none"
                />
              </label>

              {error && <p className="pesan-error" role="alert">{error}</p>}

              <button
                type="submit"
                disabled={status === "mengirim"}
                className="tombol tombol-utama tombol-besar w-full" aria-busy={status === "mengirim"}
              >
                {status === "mengirim" ? "Mengirim..." : "Kirim ulasan"}
              </button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
