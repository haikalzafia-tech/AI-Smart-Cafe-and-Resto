"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import HeaderPelanggan from "../components/HeaderPelanggan";
import { Kilau, useKartu3D } from "../components/Kartu3D";
import PilihAlergi, { useAlergi } from "../components/Alergi";
import Geser from "../components/Geser";
import { API } from "../lib/api";
import { useMeja } from "../components/WajibScan";
import { useKeranjang } from "../components/Keranjang";
import {
  ambilMenuMirip,
  ambilRekomendasiPersonal,
  amanUntuk,
  ikonMenu,
  kirimReaksi,
  labelAlergen,
  reaksiSaya,
  rupiah,
  type HasilPersonal,
  type Menu,
  type MenuMirip,
} from "../lib/menu";

const KATEGORI = [
  { id: "makanan", label: "Makanan" },
  { id: "minuman", label: "Minuman" },
  { id: "dessert", label: "Dessert" },
  { id: "alkohol", label: "Alkohol" },
  { id: "lainnya", label: "Lainnya" },
];

/* Label suhu: semua memakai komponen badge yang sama, dibedakan oleh teks (bukan warna saja) */
const SUHU: Record<string, { teks: string } | undefined> = {
  hangat: { teks: "Hangat" },
  dingin: { teks: "Dingin" },
  fleksibel: { teks: "Hot / ice" },
};

type Reaksi = Record<number, 1 | -1>;

/* PLG-03: filter harga */
const RENTANG_HARGA = [
  { id: "semua", label: "Semua harga", min: 0, maks: Infinity },
  { id: "hemat", label: "Di bawah Rp40rb", min: 0, maks: 39999 },
  { id: "sedang", label: "Rp40rb–70rb", min: 40000, maks: 70000 },
  { id: "premium", label: "Di atas Rp70rb", min: 70001, maks: Infinity },
];

type Rekomendasi = {
  judul: string;
  label_waktu: string;
  cuaca: { ok: boolean; kondisi: string | null; suhu: number | null; deskripsi: string; lokasi: string };
  menu: (Menu & { alasan: string; kecocokan?: number })[];
};

export default function HalamanMenu() {
  const sesi = useMeja();
  const keranjang = useKeranjang();
  const [menu, setMenu] = useState<Menu[]>([]);
  const [kategori, setKategori] = useState("makanan");
  const [cari, setCari] = useState("");
  const [memuat, setMemuat] = useState(true);
  const [error, setError] = useState("");
  const [reaksi, setReaksi] = useState<Reaksi>({});
  const [sibuk, setSibuk] = useState<number | null>(null);
  const [dibukaId, setDibukaId] = useState<number | null>(null);
  const [pesan, setPesan] = useState("");
  const [harga, setHarga] = useState("semua");
  // HP: baris filter harga disembunyikan saat menggulir ke bawah supaya header tidak memakan layar
  const [ringkas, setRingkas] = useState(false);
  useEffect(() => {
    const cek = () => setRingkas((r) => (r ? window.scrollY > 40 : window.scrollY > 140));
    window.addEventListener("scroll", cek, { passive: true });
    return () => window.removeEventListener("scroll", cek);
  }, []);
  const [rek, setRek] = useState<Rekomendasi | null>(null);
  const [personal, setPersonal] = useState<HasilPersonal | null>(null);
  const kodeMeja = sesi?.kode ?? "";
  const alergi = useAlergi();
  const kunciAlergi = alergi.join(",");

  // Muat menu, lalu perbarui diam-diam tiap 60 detik / saat tab dibuka lagi,
  // supaya perubahan "habis/tersedia" dari admin langsung terlihat (ADM-02).
  useEffect(() => {
    setReaksi(reaksiSaya());
    let pertama = true;
    const muat = () =>
      fetch(`${API}/api/menu/`)
        .then((r) => {
          if (!r.ok) throw new Error("Menu gagal dimuat. Muat ulang halaman ini.");
          return r.json();
        })
        .then((d: Menu[]) => {
          setMenu(d);
          setError("");
        })
        .catch((e: Error) => {
          if (pertama) setError(e.message === "Failed to fetch" ? "Server tidak bisa dihubungi. Panggil pelayan kami." : e.message);
        })
        .finally(() => {
          pertama = false;
          setMemuat(false);
        });
    muat();
    const t = setInterval(muat, 60_000);
    const saatTerlihat = () => document.visibilityState === "visible" && muat();
    document.addEventListener("visibilitychange", saatTerlihat);
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", saatTerlihat);
    };
  }, []);

  // PLG-02: rekomendasi sesuai cuaca & waktu, diperbarui tiap 10 menit
  useEffect(() => {
    const muat = () =>
      fetch(`${API}/api/rekomendasi/?kode=${encodeURIComponent(kodeMeja)}&alergi=${kunciAlergi}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d: Rekomendasi | null) => d && setRek(d))
        .catch(() => {});
    muat();
    const t = setInterval(muat, 10 * 60_000);
    return () => clearInterval(t);
  }, [kodeMeja, kunciAlergi]);

  // PLG-07: "Mungkin kamu suka", dimuat ulang setiap kali like/dislike atau isi keranjang berubah
  const idKeranjang = useMemo(
    () => [...new Set(keranjang.items.map((i) => i.menuId))].sort((a, b) => a - b).join(","),
    [keranjang.items]
  );
  const jejakReaksi = useMemo(
    () => Object.entries(reaksi).map(([id, n]) => `${id}:${n}`).sort().join(","),
    [reaksi]
  );
  useEffect(() => {
    if (!kodeMeja) return;
    let batal = false;
    const ids = idKeranjang ? idKeranjang.split(",").map(Number) : [];
    ambilRekomendasiPersonal(kodeMeja, ids, kunciAlergi ? kunciAlergi.split(",") : [])
      .then((d) => !batal && setPersonal(d))
      .catch(() => {});
    return () => {
      batal = true;
    };
  }, [kodeMeja, idKeranjang, jejakReaksi, kunciAlergi]);

  // Dibuka dari chat: /menu?buka=12 langsung membuka detail menu itu
  useEffect(() => {
    if (!menu.length) return;
    const id = Number(new URLSearchParams(window.location.search).get("buka"));
    if (id && menu.some((m) => m.id === id)) {
      setDibukaId(id);
      window.history.replaceState(null, "", "/menu");
    }
  }, [menu]);

  useEffect(() => {
    if (!pesan) return;
    const t = setTimeout(() => setPesan(""), 2200);
    return () => clearTimeout(t);
  }, [pesan]);

  const beriReaksi = async (m: Menu, pilih: 1 | -1) => {
    if (!sesi || sibuk) return;
    const baru = reaksi[m.id] === pilih ? 0 : pilih; // klik lagi = batal
    setSibuk(m.id);
    try {
      const d = await kirimReaksi(m.id, baru, sesi.kode);
      setMenu((l) => l.map((x) => (x.id === d.id ? { ...x, suka: d.suka, tidak_suka: d.tidak_suka } : x)));
      setReaksi((r) => {
        const s = { ...r };
        if (baru === 0) delete s[m.id];
        else s[m.id] = baru;
        return s;
      });
    } catch (e) {
      setPesan((e as Error).message);
    } finally {
      setSibuk(null);
    }
  };

  const kelompok = useMemo(() => {
    const kata = cari.trim().toLowerCase();
    const r = RENTANG_HARGA.find((x) => x.id === harga) ?? RENTANG_HARGA[0];
    const terpilih = menu.filter(
      (m) =>
        (kata
          ? `${m.nama} ${m.deskripsi} ${m.subkategori} ${m.tag.join(" ")}`.toLowerCase().includes(kata)
          : m.kategori === kategori) &&
        m.harga >= r.min &&
        m.harga <= r.maks &&
        amanUntuk(m, alergi)
    );
    const peta = new Map<string, Menu[]>();
    for (const m of terpilih) {
      if (!peta.has(m.subkategori)) peta.set(m.subkategori, []);
      peta.get(m.subkategori)!.push(m);
    }
    return [...peta.entries()];
  }, [menu, kategori, cari, harga, alergi]);

  const favorit = useMemo(
    () =>
      menu
        .filter((m) => !m.beralkohol && m.kategori !== "lainnya" && m.suka > 0 && amanUntuk(m, alergi))
        .sort((a, b) => b.suka - b.tidak_suka - (a.suka - a.tidak_suka) || b.suka - a.suka)
        .slice(0, 8),
    [menu, alergi]
  );
  const tersembunyi = menu.filter((m) => !amanUntuk(m, alergi)).length;

  const dibuka = menu.find((m) => m.id === dibukaId) ?? null;
  const tutupDetail = useCallback(() => setDibukaId(null), []);
  const bukaDetail = useCallback((m: Menu) => setDibukaId(m.id), []);

  // Pakai data dari daftar menu (jumlah like ikut ter-update), alasan dari mesin rekomendasi
  const rekMenu = (rek?.menu ?? [])
    .map((r) => {
      const m = menu.find((x) => x.id === r.id);
      return m && m.tersedia && amanUntuk(m, alergi) ? { m, alasan: r.alasan, kecocokan: r.kecocokan } : null;
    })
    .filter((x): x is { m: Menu; alasan: string; kecocokan: number | undefined } => x !== null);

  const personalMenu = (personal?.menu ?? [])
    .map((r) => {
      const m = menu.find((x) => x.id === r.id);
      return m && m.tersedia && amanUntuk(m, alergi) ? { m, alasan: r.alasan } : null;
    })
    .filter((x): x is { m: Menu; alasan: string } => x !== null);

  const kategoriAda = KATEGORI.filter((k) => menu.some((m) => m.kategori === k.id));
  const propsKartu = { reaksi, sibuk, onReaksi: beriReaksi, onBuka: bukaDetail };

  return (
    <div className="min-h-screen bg-krem text-teks">
      <HeaderPelanggan judul="Menu" kembali={{ href: "/", label: "Beranda" }}>
        <div className="wadah space-y-2 pb-3">
          <div className="flex items-center gap-2">
            <input
              type="search"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
              placeholder="Cari: pedas, seafood, matcha, kopi..."
              aria-label="Cari menu"
              className="input min-w-0 flex-1 md:max-w-xl"
            />
            <PilihAlergi tersembunyi={tersembunyi} />
          </div>
          <div className="flex flex-col gap-2 md:flex-row md:items-center md:gap-3">
            {!cari && (
              <Geser label="Kategori menu" luar="md:shrink-0 md:max-w-[50%]" className="gap-2 py-0.5" panah={false}>
                {kategoriAda.map((k) => (
                  <button key={k.id} onClick={() => setKategori(k.id)} aria-pressed={kategori === k.id} className="chip">
                    {k.label}
                  </button>
                ))}
              </Geser>
            )}
            {!cari && <span className="hidden h-7 w-px shrink-0 bg-garis-muda md:block" aria-hidden="true" />}
            <Geser label="Filter harga" luar={`md:flex-1 ${ringkas ? "max-md:hidden" : ""}`} className="gap-2 py-0.5" panah={false}>
              {RENTANG_HARGA.map((r) => (
                <button key={r.id} onClick={() => setHarga(r.id)} aria-pressed={harga === r.id} className="chip">
                  {r.label}
                </button>
              ))}
            </Geser>
          </div>
        </div>
      </HeaderPelanggan>

      <main className="wadah pb-32 pt-6">
        {memuat && <p className="py-10 text-center text-sm text-teks-lemah" aria-busy="true">Memuat menu...</p>}
        {error && <p className="pesan-error" role="alert">{error}</p>}

        {!cari && rek && rekMenu.length > 0 && (
          <section className="mb-10 rounded-kartu bg-secondary px-4 pb-3 pt-5 text-white sm:px-6 lg:px-8 lg:pt-7" aria-labelledby="judul-rekomendasi">
            <p className="text-sm text-white/85">
              {rek.cuaca.ok
                ? `${rek.cuaca.lokasi}, ${rek.cuaca.deskripsi.toLowerCase()} ${rek.cuaca.suhu}°C`
                : `${rek.label_waktu} hari di ${rek.cuaca.lokasi}`}
            </p>
            <h2 id="judul-rekomendasi" className="mb-4 font-judul text-2xl font-bold leading-tight text-white sm:text-3xl">{rek.judul}</h2>
            <Geser label="rekomendasi cuaca" pad={16} luar="-mx-4 sm:-mx-6 lg:-mx-8" className="gap-4 px-4 pb-5 pt-1 sm:gap-5 sm:px-6 lg:px-8">
              {rekMenu.map(({ m, alasan, kecocokan }) => (
                <div key={m.id} className="flex w-[200px] shrink-0 snap-start flex-col gap-2 text-teks sm:w-[232px]">
                  <div className="min-h-[3.6em]">
                    <p className="text-sm leading-snug text-white/85">{alasan}</p>
                    {kecocokan !== undefined && kecocokan > 0 && (
                      <span className="badge badge-sorot mt-1" title="Certainty factor sistem pakar">
                        {kecocokan}% cocok
                      </span>
                    )}
                  </div>
                  <KartuMenu m={m} {...propsKartu} />
                </div>
              ))}
            </Geser>
          </section>
        )}

        {!cari && personalMenu.length > 0 && (
          <section className="mb-10">
            <h2 className="judul-bagian mb-1">Mungkin kamu suka</h2>
            <p className="mb-4 text-sm text-teks-lemah">Dipilih dari menu yang kamu sukai dan isi keranjangmu.</p>
            <Geser label="menu pilihan untukmu" pad={16} luar="-mx-4 sm:-mx-6 lg:-mx-8" className="gap-4 px-4 pb-4 pt-1 sm:gap-5 sm:px-6 lg:px-8">
              {personalMenu.map(({ m, alasan }) => (
                <div key={m.id} className="flex w-[200px] shrink-0 snap-start flex-col gap-2 sm:w-[232px]">
                  <p className="min-h-[2.5em] text-sm leading-snug text-teks-lemah">{alasan}</p>
                  <KartuMenu m={m} {...propsKartu} />
                </div>
              ))}
            </Geser>
          </section>
        )}

        {!cari && personal?.cold_start && (
          <p className="pesan-info mb-10">
            Beri 👍 pada {personal.minimal ?? 2} menu atau masukkan ke keranjang, nanti kami carikan menu yang sesuai seleramu.
          </p>
        )}

        {!cari && favorit.length > 0 && (
          <section className="mb-10">
            <h2 className="judul-bagian mb-1">Paling disukai pengunjung</h2>
            <p className="mb-4 text-sm text-teks-lemah">Dari jempol tamu-tamu Treehouse.</p>
            <Geser label="menu favorit pengunjung" pad={16} luar="-mx-4 sm:-mx-6 lg:-mx-8" className="gap-4 px-4 pb-4 pt-1 sm:gap-5 sm:px-6 lg:px-8">
              {favorit.map((m) => (
                <div key={m.id} className="w-[200px] shrink-0 snap-start sm:w-[232px]">
                  <KartuMenu m={m} {...propsKartu} />
                </div>
              ))}
            </Geser>
          </section>
        )}

        {!memuat && !error && kelompok.length === 0 && (
          <p className="py-10 text-center text-sm text-teks-lemah">
            {cari
              ? <>Tidak ada menu dengan kata &ldquo;{cari}&rdquo; di rentang harga ini. Coba kata lain atau pilih &ldquo;Semua harga&rdquo;.</>
              : <>Belum ada menu di rentang harga ini. Pilih &ldquo;Semua harga&rdquo; untuk melihat semuanya.</>}
          </p>
        )}

        {kelompok.map(([sub, daftar]) => (
          <section key={sub} className="mb-12">
            <h2 className="judul-bagian mb-4 border-b border-garis-muda pb-2">
              {sub}
            </h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-5 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
              {daftar.map((m) => (
                <KartuMenu key={m.id} m={m} {...propsKartu} />
              ))}
            </div>
          </section>
        ))}

        <p className="text-center text-xs text-teks-lemah">Harga belum termasuk pajak dan service.</p>
      </main>

      {keranjang.jumlah > 0 && (
        <Link
          href="/keranjang"
          className="tombol tombol-utama tombol-besar fixed inset-x-4 bottom-4 z-30 mx-auto max-w-[560px] justify-between shadow-lg"
        >
          <span>Lihat keranjang ({keranjang.jumlah})</span>
          <span>{rupiah(keranjang.total)}</span>
        </Link>
      )}

      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 top-24 z-50 flex justify-center px-4">
        {pesan && <p role="status" className="animate-pop rounded-tombol bg-secondary px-4 py-2.5 text-sm text-white shadow-lg">{pesan}</p>}
      </div>

      {dibuka && (
        <DetailMenu
          key={dibuka.id}
          m={dibuka}
          reaksiSaya={reaksi[dibuka.id]}
          sibuk={sibuk === dibuka.id}
          onReaksi={(p) => beriReaksi(dibuka, p)}
          onTutup={tutupDetail}
          onBukaLain={(id) => setDibukaId(id)}
          onTambah={(varian, harga, jumlah, catatan) => {
            keranjang.tambah({ menuId: dibuka.id, nama: dibuka.nama, varian, harga, jumlah, catatan, foto: dibuka.foto });
            setPesan(`${dibuka.nama} masuk keranjang`);
            setDibukaId(null);
          }}
        />
      )}
    </div>
  );
}

/* ---------- Kartu menu ---------- */

type KartuProps = {
  m: Menu;
  reaksi: Record<number, 1 | -1>;
  sibuk: number | null;
  onReaksi: (m: Menu, p: 1 | -1) => void;
  onBuka: (m: Menu) => void;
};

function KartuMenu({ m, reaksi, sibuk, onReaksi, onBuka }: KartuProps) {
  const suhu = SUHU[m.suhu];
  const tilt = useKartu3D<HTMLDivElement>();

  return (
    <div className="kartu-3d-wadah h-full">
    <div {...tilt} className={`kartu kartu-3d flex h-full flex-col p-2 ${m.tersedia ? "" : "grayscale-[.7]"}`}>
      {/* Foto: lapisan paling depan */}
      <button
        type="button"
        onClick={() => onBuka(m)}
        aria-label={`Lihat ${m.nama}`}
        className="lapisan-depan relative block aspect-[4/3] overflow-hidden rounded-tombol bg-primary-muda shadow-md"
      >
        <Foto m={m} />
        <Kilau />
        {m.best_seller && <span className="badge badge-sorot absolute left-2 top-2">★ Best seller</span>}
        {!m.tersedia && (
          <span className="absolute inset-0 grid place-items-center bg-black/50 text-sm font-semibold text-white">Sedang habis</span>
        )}
      </button>

      {/* Isi: lapisan tengah */}
      <div className="lapisan-tengah flex flex-1 flex-col px-1 pt-2.5">
        <h3 className="text-base font-semibold leading-snug text-teks">
          <button type="button" onClick={() => onBuka(m)} className="line-clamp-2 text-left hover:underline">
            {m.nama}
          </button>
        </h3>
        <p className="mt-1 text-sm font-semibold text-primary-hover">
          {m.varian.length > 0 ? `mulai ${rupiah(m.harga)}` : rupiah(m.harga)}
        </p>
        {suhu && <span className="badge badge-netral mt-1.5">{suhu.teks}</span>}

        <div className="mt-auto flex items-center justify-between gap-1 pt-3">
          <div className="flex gap-1">
            <TombolReaksi aktif={reaksi[m.id] === 1} jumlah={m.suka} label="Suka" ikon="👍" disabled={sibuk === m.id} onClick={() => onReaksi(m, 1)} />
            <TombolReaksi aktif={reaksi[m.id] === -1} jumlah={m.tidak_suka} label="Tidak suka" ikon="👎" disabled={sibuk === m.id} onClick={() => onReaksi(m, -1)} />
          </div>
          <button
            type="button"
            onClick={() => onBuka(m)}
            disabled={!m.tersedia}
            aria-label={`Tambah ${m.nama}`}
            className="tombol tombol-utama tombol-ikon shrink-0 text-xl"
          >
            +
          </button>
        </div>
      </div>
    </div>
    </div>
  );
}

function Foto({ m, besar = false }: { m: Menu; besar?: boolean }) {
  if (!m.foto)
    return (
      <span className="grid h-full w-full place-items-center bg-primary-muda">
        <span className={besar ? "text-7xl" : "text-5xl"} aria-hidden="true">{ikonMenu(m)}</span>
      </span>
    );
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={m.foto} alt={m.nama} loading="lazy" className="h-full w-full object-cover" />;
}

function TombolReaksi(p: { aktif: boolean; jumlah: number; label: string; ikon: string; disabled: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={p.onClick}
      disabled={p.disabled}
      aria-pressed={p.aktif}
      aria-label={`${p.label} (${p.jumlah})`}
      className="chip gap-1 px-2.5 text-sm"
    >
      <span aria-hidden="true">{p.ikon}</span>
      {p.jumlah}
    </button>
  );
}

/* ---------- Detail + tambah ke keranjang ---------- */

function DetailMenu(p: {
  m: Menu;
  reaksiSaya?: 1 | -1;
  sibuk: boolean;
  onReaksi: (pilih: 1 | -1) => void;
  onTutup: () => void;
  onBukaLain: (id: number) => void;
  onTambah: (varian: string | null, harga: number, jumlah: number, catatan: string) => void;
}) {
  const { m } = p;
  const [varian, setVarian] = useState(m.varian[0]?.nama ?? null);
  const [jumlah, setJumlah] = useState(1);
  const [catatan, setCatatan] = useState("");
  const harga = m.varian.find((v) => v.nama === varian)?.harga ?? m.harga;
  const tutup = useRef<HTMLButtonElement>(null);
  const { onTutup } = p;
  const [mirip, setMirip] = useState<MenuMirip[] | null>(null);
  const alergiTamu = useAlergi().join(",");

  // PLG-06: menu yang mirip dengan menu ini (content-based filtering)
  useEffect(() => {
    let batal = false;
    ambilMenuMirip(m.id, 4, alergiTamu ? alergiTamu.split(",") : [])
      .then((d) => !batal && setMirip(d))
      .catch(() => !batal && setMirip([]));
    return () => {
      batal = true;
    };
  }, [m.id, alergiTamu]);

  useEffect(() => {
    tutup.current?.focus();
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onTutup();
    };
    window.addEventListener("keydown", esc);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", esc);
      document.body.style.overflow = "";
    };
  }, [onTutup]);

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-teks/60 sm:items-center sm:p-6" onClick={onTutup}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={m.nama}
        onClick={(e) => e.stopPropagation()}
        className="max-h-[92vh] w-full max-w-[480px] animate-fade-up overflow-y-auto rounded-t-kartu bg-white sm:rounded-kartu"
      >
        <div className="relative aspect-[16/10] overflow-hidden rounded-t-kartu bg-primary-muda">
          <Foto m={m} besar />
          <button
            ref={tutup}
            type="button"
            onClick={onTutup}
            aria-label="Tutup"
            className="tombol tombol-garis tombol-ikon absolute right-3 top-3 text-lg shadow"
          >
            ✕
          </button>
        </div>

        <div className="space-y-4 p-5">
          <div>
            <h2 className="font-judul text-2xl font-bold leading-tight text-secondary">{m.nama}</h2>
            {m.deskripsi && <p className="mt-1.5 text-sm leading-relaxed text-teks-lemah">{m.deskripsi}</p>}
            {(m.alergen ?? []).length > 0 && (
              <p className="mt-2 text-sm text-teks">
                <span className="badge badge-netral mr-1.5">Mengandung</span>
                {m.alergen.map(labelAlergen).join(", ")}
                <span className="block text-xs text-teks-lemah">Dideteksi otomatis dari deskripsi. Konfirmasi ke pelayan bila punya alergi.</span>
              </p>
            )}
          </div>

          <div className="flex items-center gap-2">
            <span className="text-sm text-teks-lemah">Suka menu ini?</span>
            <TombolReaksi aktif={p.reaksiSaya === 1} jumlah={m.suka} label="Suka" ikon="👍" disabled={p.sibuk} onClick={() => p.onReaksi(1)} />
            <TombolReaksi aktif={p.reaksiSaya === -1} jumlah={m.tidak_suka} label="Tidak suka" ikon="👎" disabled={p.sibuk} onClick={() => p.onReaksi(-1)} />
          </div>

          {m.varian.length > 0 && (
            <fieldset>
              <legend className="label mb-2">Pilih ukuran</legend>
              <div className="space-y-2">
                {m.varian.map((v) => (
                  <label
                    key={v.nama}
                    data-terpilih={varian === v.nama}
                    className="kartu flex min-h-11 cursor-pointer items-center justify-between px-4 py-2 text-sm"
                  >
                    <span className="flex items-center gap-2">
                      <input type="radio" name="varian" checked={varian === v.nama} onChange={() => setVarian(v.nama)} className="accent-primary" />
                      {v.nama}
                    </span>
                    <span className="font-semibold text-primary-hover">{rupiah(v.harga)}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <label className="label">
            Catatan untuk dapur
            <textarea
              value={catatan}
              onChange={(e) => setCatatan(e.target.value.slice(0, 120))}
              rows={2}
              placeholder="Contoh: tidak pedas, es sedikit"
              className="input mt-1.5 resize-none"
            />
          </label>

          <div className="flex items-center gap-3 pt-1">
            <div className="flex items-center rounded-tombol border border-garis bg-white">
              <button type="button" onClick={() => setJumlah((j) => Math.max(1, j - 1))} aria-label="Kurangi" className="tombol tombol-hantu tombol-ikon text-xl">−</button>
              <span className="w-6 text-center font-semibold" aria-live="polite">{jumlah}</span>
              <button type="button" onClick={() => setJumlah((j) => Math.min(50, j + 1))} aria-label="Tambah jumlah" className="tombol tombol-hantu tombol-ikon text-xl">+</button>
            </div>
            <button
              type="button"
              disabled={!m.tersedia}
              onClick={() => p.onTambah(varian, harga, jumlah, catatan)}
              className="tombol tombol-utama tombol-besar flex-1 justify-between"
            >
              <span>{m.tersedia ? "Tambah ke keranjang" : "Sedang habis"}</span>
              <span>{rupiah(harga * jumlah)}</span>
            </button>
          </div>

          {mirip && mirip.length > 0 && (
            <section className="border-t border-garis-muda pt-4">
              <h3 className="mb-3 font-judul text-lg font-bold text-secondary">Mirip dengan menu ini</h3>
              <ul className="-mx-5 flex snap-x gap-3 overflow-x-auto px-5 pb-1">
                {mirip.map((x) => (
                  <li key={x.id} className="w-[132px] shrink-0 snap-start">
                    <button
                      type="button"
                      onClick={() => p.onBukaLain(x.id)}
                      className="w-full rounded-tombol text-left"
                    >
                      <span className="block aspect-square overflow-hidden rounded-tombol bg-primary-muda">
                        <Foto m={x} />
                      </span>
                      <span className="mt-1.5 line-clamp-2 block text-sm font-semibold leading-tight">{x.nama}</span>
                      <span className="block text-sm text-teks-lemah">
                        {rupiah(x.harga)} · {Math.round(x.kemiripan * 100)}% mirip
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
