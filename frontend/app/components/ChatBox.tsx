"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { API } from "../lib/api";
import { alergiSaya, idPemilih, ikonMenu, rupiah, type Menu } from "../lib/menu";
import type { SesiMeja } from "../lib/sesiMeja";
import { useKeranjang } from "./Keranjang";

type MenuChat = Menu & { alasan?: string; kecocokan?: number | null };
type Pesan = {
  peran: "tamu" | "asisten";
  teks: string;
  menu?: MenuChat[];
  pemahaman?: string[];
  saran?: string[];
  penutup?: string;
};
type Konteks = Record<string, unknown>;

const SAPAAN: Pesan = {
  peran: "asisten",
  teks: "Halo, Kak! Selamat datang di Treehouse. Aku asisten menu yang siap bantu kamu pilih makanan dan minuman. Cerita aja lagi pengen apa, misalnya \"kopi dingin tanpa susu\" atau \"mie pedas di bawah 60rb\".",
  saran: ["Menu yang paling direkomendasikan", "Kopi buat santai", "Lagi lapar banget", "Yang segar dong", "Dessert manis"],
};

export default function ChatBox({ sesi }: { sesi: SesiMeja }) {
  const keranjang = useKeranjang();
  const router = useRouter();
  const [buka, setBuka] = useState(false);
  const [pesan, setPesan] = useState<Pesan[]>([SAPAAN]);
  const [input, setInput] = useState("");
  const [sibuk, setSibuk] = useState(false);
  const [info, setInfo] = useState("");
  const konteks = useRef<Konteks>({});
  const bawah = useRef<HTMLDivElement>(null);
  const kolom = useRef<HTMLInputElement>(null);

  useEffect(() => {
    bawah.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [pesan, sibuk]);

  useEffect(() => {
    if (!buka) return;
    kolom.current?.focus();
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setBuka(false);
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [buka]);

  useEffect(() => {
    if (!info) return;
    const t = setTimeout(() => setInfo(""), 2000);
    return () => clearTimeout(t);
  }, [info]);

  const tambah = (m: Menu) => {
    keranjang.tambah({ menuId: m.id, nama: m.nama, varian: null, harga: m.harga, jumlah: 1, catatan: "", foto: m.foto });
    setInfo(`${m.nama} masuk keranjang`);
  };

  const kirim = async (teks: string) => {
    teks = teks.trim();
    if (!teks || sibuk || !sesi) return;
    setPesan((p) => [...p, { peran: "tamu", teks }]);
    setInput("");
    setSibuk(true);
    try {
      const r = await fetch(`${API}/api/chat/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kode: sesi.kode,
          pesan: teks,
          alergi: alergiSaya(),
          konteks: konteks.current,
          pemilih: idPemilih(),
          keranjang: keranjang.items.map((x) => x.menuId),
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail ?? "Chat sedang bermasalah.");
      konteks.current = d.konteks ?? {};
      const target = (d.menu as MenuChat[] | undefined)?.find((m) => m.id === d.aksi?.tambah);
      if (target) tambah(target); // "masukin ke keranjang" dari chat
      setPesan((p) => [
        ...p,
        { peran: "asisten", teks: d.balasan, menu: d.menu, pemahaman: d.pemahaman, saran: d.saran, penutup: d.penutup },
      ]);
    } catch (e) {
      const m = (e as Error).message;
      setPesan((p) => [
        ...p,
        { peran: "asisten", teks: m === "Failed to fetch" ? "Server tidak bisa dihubungi. Coba lagi sebentar ya." : m },
      ]);
    } finally {
      setSibuk(false);
    }
  };

  const kirimForm = (e: FormEvent) => {
    e.preventDefault();
    kirim(input);
  };

  const mulaiUlang = () => {
    konteks.current = {};
    setPesan([SAPAAN]);
  };

  const lihat = (m: Menu) => {
    setBuka(false);
    router.push(`/menu?buka=${m.id}`);
  };

  const terakhir = pesan.length - 1;

  return (
    <>
      {!buka && (
        <button
          type="button"
          onClick={() => setBuka(true)}
          aria-label="Tanya rekomendasi menu"
          className="tombol tombol-utama tombol-besar fixed bottom-24 right-4 z-30 rounded-full pl-4 pr-5 shadow-lg"
        >
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden="true">
            <path d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm4 7a1.3 1.3 0 1 0 0-2.6A1.3 1.3 0 0 0 8 11Zm4 0a1.3 1.3 0 1 0 0-2.6 1.3 1.3 0 0 0 0 2.6Zm4 0a1.3 1.3 0 1 0 0-2.6 1.3 1.3 0 0 0 0 2.6Z" />
          </svg>
          Tanya menu
        </button>
      )}

      {buka && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Chat rekomendasi menu"
          className="fixed inset-0 z-50 flex animate-fade-up flex-col bg-krem font-sans text-teks sm:inset-auto sm:bottom-6 sm:right-6 sm:h-[640px] sm:max-h-[calc(100vh-3rem)] sm:w-[400px] sm:overflow-hidden sm:rounded-kartu sm:border sm:border-garis-muda sm:shadow-xl"
        >
          <header className="flex items-center justify-between gap-2 border-b border-garis-muda bg-white px-4 py-2.5">
            <div className="min-w-0">
              <p className="font-judul text-lg font-bold leading-tight text-secondary">Tanya menu</p>
              <p className="truncate text-sm text-teks-lemah">Meja {sesi.nomor} · asisten menu buatan Treehouse</p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              {pesan.length > 1 && (
                <button type="button" onClick={mulaiUlang} className="tombol tombol-hantu tombol-kecil">
                  Mulai ulang
                </button>
              )}
              <button
                type="button"
                onClick={() => setBuka(false)}
                aria-label="Tutup chat"
                className="tombol tombol-hantu tombol-ikon text-lg"
              >
                ✕
              </button>
            </div>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto px-3 py-4" aria-live="polite">
            {pesan.map((p, i) => (
              <div key={i} className={p.peran === "tamu" ? "flex justify-end" : "flex flex-col items-start gap-2"}>
                <p
                  className={`max-w-[88%] whitespace-pre-line rounded-kartu px-3.5 py-2.5 text-sm leading-relaxed ${
                    p.peran === "tamu" ? "rounded-br-tombol bg-primary text-white" : "rounded-bl-tombol border border-garis-muda bg-white text-teks"
                  }`}
                >
                  {p.teks}
                </p>
                {p.pemahaman && p.pemahaman.length > 0 && (
                  <div className="flex max-w-full flex-wrap items-center gap-1.5 text-xs text-teks-lemah">
                    <span>Aku tangkap:</span>
                    {p.pemahaman.map((x) => (
                      <span key={x} className="badge badge-netral">{x}</span>
                    ))}
                  </div>
                )}
                {p.menu && p.menu.length > 0 && (
                  <ul className="w-full space-y-2">
                    {p.menu.map((m) => (
                      <li key={m.id} className="kartu flex items-center gap-3 p-2">
                        <button type="button" onClick={() => lihat(m)} className="h-14 w-14 shrink-0 overflow-hidden rounded-tombol bg-primary-muda" aria-label={`Lihat ${m.nama}`}>
                          {m.foto ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img src={m.foto} alt="" className="h-full w-full object-cover" />
                          ) : (
                            <span className="grid h-full w-full place-items-center text-2xl" aria-hidden="true">{ikonMenu(m)}</span>
                          )}
                        </button>
                        <button type="button" onClick={() => lihat(m)} className="min-w-0 flex-1 text-left">
                          <span className="block truncate text-sm font-semibold">{m.nama}</span>
                          <span className="flex flex-wrap items-center gap-x-2 text-sm">
                            <span className="font-semibold text-primary-hover">
                              {m.varian.length > 0 ? `mulai ${rupiah(m.harga)}` : rupiah(m.harga)}
                            </span>
                            {m.kecocokan != null && m.kecocokan > 0 && (
                              <span className="text-xs font-semibold text-secondary">{m.kecocokan}% cocok</span>
                            )}
                          </span>
                          {m.alasan && <span className="block truncate text-xs text-teks-lemah">{m.alasan}</span>}
                        </button>
                        {m.varian.length === 0 ? (
                          <button
                            type="button"
                            onClick={() => tambah(m)}
                            aria-label={`Tambah ${m.nama} ke keranjang`}
                            className="tombol tombol-utama tombol-ikon shrink-0 text-xl"
                          >
                            +
                          </button>
                        ) : (
                          <button type="button" onClick={() => lihat(m)} className="tombol tombol-garis tombol-kecil shrink-0">
                            Pilih ukuran
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
                {p.penutup && (
                  <p className="max-w-[88%] rounded-kartu rounded-bl-tombol border border-garis-muda bg-white px-3.5 py-2.5 text-sm leading-relaxed">
                    {p.penutup}
                  </p>
                )}
                {i === terakhir && !sibuk && p.peran === "asisten" && p.saran && p.saran.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1" aria-label="Saran pertanyaan">
                    {p.saran.map((s) => (
                      <button key={s} type="button" onClick={() => kirim(s)} className="chip">
                        {s}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {sibuk && <p aria-busy="true" className="w-fit rounded-kartu rounded-bl-tombol border border-garis-muda bg-white px-3.5 py-2.5 text-sm text-teks-lemah">Sedang memilihkan...</p>}
            <div ref={bawah} />
          </div>

          {info && <p role="status" className="mx-3 mb-2 rounded-tombol bg-secondary px-4 py-2 text-center text-sm text-white">{info}</p>}

          <form onSubmit={kirimForm} className="flex gap-2 border-t border-garis-muda bg-white p-3">
            <input
              ref={kolom}
              value={input}
              onChange={(e) => setInput(e.target.value.slice(0, 500))}
              placeholder="Contoh: es kopi tanpa susu di bawah 40rb"
              aria-label="Tulis pesan"
              className="input min-w-0 flex-1"
            />
            <button
              type="submit"
              disabled={sibuk || !input.trim()}
              className="tombol tombol-utama"
            >
              Kirim
            </button>
          </form>
        </div>
      )}
    </>
  );
}
