"use client";

import { type ReactNode } from "react";
import { useMeja } from "./components/WajibScan";
import Image from "next/image";
import Link from "next/link";
import { Kilau, useKartu3D } from "./components/Kartu3D";
import { useKeranjang } from "./components/Keranjang";
import CuacaNavbar from "./components/CuacaNavbar";


/* ---------- Ikon (inline SVG, tanpa dependensi) ---------- */
const IkonLokasi = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden="true">
    <path d="M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7Zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5Z" />
  </svg>
);

const IkonKeranjang = () => (
  <svg viewBox="0 0 24 24" className="h-7 w-7" fill="currentColor" aria-hidden="true">
    <path d="M7 18a2 2 0 1 0 0 4 2 2 0 0 0 0-4Zm10 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM1 2v2h2l3.6 7.6-1.4 2.4A2 2 0 0 0 7 17h12v-2H7.4l1.1-2h7.5a2 2 0 0 0 1.8-1l3.6-6.5A1 1 0 0 0 20.5 4H5.2l-.9-2H1Z" />
  </svg>
);

const IkonMenu = () => (
  <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M3 18h18" />
    <path d="M5 18a7 7 0 0 1 14 0" />
    <path d="M12 8V6" />
    <circle cx="12" cy="5" r="1" />
  </svg>
);

const IkonBintang = () => (
  <svg viewBox="0 0 24 24" className="h-6 w-6" fill="currentColor" aria-hidden="true">
    <path d="m12 2.5 2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9L12 2.5Z" />
  </svg>
);

const IkonInstagram = () => (
  <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
    <rect x="3" y="3" width="18" height="18" rx="5" />
    <circle cx="12" cy="12" r="4" />
    <circle cx="17.2" cy="6.8" r="1" fill="currentColor" stroke="none" />
  </svg>
);

const IkonPanah = () => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M5 12h14M13 6l6 6-6 6" />
  </svg>
);

/* Hiasan daun di pojok kartu */
const HiasanDaun = ({ className = "" }: { className?: string }) => (
  <svg viewBox="0 0 120 120" className={className} fill="currentColor" aria-hidden="true">
    <path d="M20 110C14 62 44 26 100 16c6 52-24 88-80 94Z" />
    <path d="M10 70C6 44 22 24 50 18c3 28-12 46-40 52Z" opacity="0.7" />
  </svg>
);

type KartuProps = {
  href: string;
  ikon: ReactNode;
  judul: string;
  deskripsi: string;
  eksternal?: boolean;
  delay: number;
};

/* Semua kartu aksi memakai satu gaya yang sama (warna brand), dibedakan oleh ikon dan judul */
function Kartu({ href, ikon, judul, deskripsi, eksternal, delay }: KartuProps) {
  const tilt = useKartu3D<HTMLAnchorElement>();
  const kelas = "kartu kartu-3d group relative flex min-h-[160px] flex-col gap-1.5 p-5";

  const isi = (
    <>
      {/* Hiasan & kilau dipotong di lapisan sendiri, supaya kartu tetap bisa 3D (overflow-hidden mematikan efek 3D) */}
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden rounded-kartu">
        <HiasanDaun className="absolute -right-3 -top-3 h-24 w-24 text-primary/10" />
      </span>
      <Kilau />
      <span className="lapisan-depan relative mb-2 grid h-12 w-12 place-items-center rounded-full bg-primary text-white shadow-md">{ikon}</span>
      <span className="lapisan-tengah relative text-lg font-semibold text-secondary">{judul}</span>
      <span className="lapisan-tengah relative max-w-[28ch] text-sm leading-relaxed text-teks-lemah">{deskripsi}</span>
      <span className="lapisan-depan absolute bottom-4 right-4 grid h-10 w-10 place-items-center rounded-full bg-primary-muda text-primary-hover transition-colors duration-200 group-hover:bg-primary group-hover:text-white">
        <IkonPanah />
      </span>
    </>
  );

  return (
    <div className="kartu-3d-wadah animate-fade-up" style={{ animationDelay: `${delay}ms` }}>
      {eksternal ? (
        <a {...tilt} href={href} target="_blank" rel="noopener noreferrer" className={kelas}>
          {isi}
          <span className="sr-only"> (membuka tab baru)</span>
        </a>
      ) : (
        <Link {...tilt} href={href} className={kelas}>
          {isi}
        </Link>
      )}
    </div>
  );
}

/* ---------- Halaman ---------- */
export default function Home() {
  const sesi = useMeja();
  const { jumlah: jumlahKeranjang } = useKeranjang();

  return (
    <div className="min-h-screen bg-krem text-teks">
      {/* Navbar */}
      <header className="sticky top-0 z-20 flex items-center justify-between gap-4 border-b border-garis-muda bg-white/95 px-4 py-2 backdrop-blur sm:px-6">
        <Link href="/" className="group flex items-center gap-2.5">
          <Image
            src="/logo.png"
            alt="Logo Treehouse"
            width={44}
            height={44}
            priority
            className="h-11 w-11 shrink-0 rounded-tombol object-contain"
          />
          <span className="flex flex-col leading-tight">
            <strong className="font-judul text-xl font-bold text-secondary">Treehouse</strong>
            <small className="hidden text-sm text-teks-lemah sm:block">
              Cafe and Resto
            </small>
          </span>
        </Link>

        <div className="flex items-center gap-2.5 sm:gap-5">
          {/* Cuaca asli dari API */}
          <CuacaNavbar />

          {/* Meja (dari QR, tidak bisa diubah) */}
          <div className="tombol tombol-garis tombol-kecil pointer-events-none text-primary">
            <IkonLokasi />
            <span className="text-teks">Meja {sesi?.nomor}</span>
          </div>

          {/* Keranjang */}
          <Link
            href="/keranjang"
            aria-label={`Keranjang, ${jumlahKeranjang} item`}
            className="tombol tombol-hantu tombol-ikon relative text-secondary"
          >
            <IkonKeranjang />
            <span
              key={jumlahKeranjang}
              className="absolute -right-1 -top-1 grid h-5 min-w-5 animate-pop place-items-center rounded-full bg-primary px-1 text-xs font-bold text-white"
            >
              {jumlahKeranjang}
            </span>
          </Link>
        </div>
      </header>

      <main>
        {/* Hero — foto /public/hero-menu.png */}
        <section className="relative flex min-h-[270px] items-center overflow-hidden px-4 py-10 text-white sm:min-h-[340px] sm:px-6">
          <Image
            src="/hero-men.png"
            alt=""
            fill
            priority
            sizes="100vw"
            className="animate-kenburns object-cover"
          />
          <div
            className="absolute inset-0 bg-[linear-gradient(90deg,rgba(15,40,30,0.78)_0%,rgba(15,40,30,0.35)_55%,rgba(15,40,30,0.05)_100%)]"
            aria-hidden="true"
          />
          <div className="relative mx-auto w-full max-w-[1100px]">
            <p className="mb-2 animate-fade-up text-sm font-medium uppercase tracking-[0.2em] text-white/90">Welcome to</p>
            <h1
              className="mb-3 animate-fade-up font-judul text-[clamp(2rem,5vw,3.4rem)] font-bold leading-[1.1] text-white drop-shadow"
              style={{ animationDelay: "300ms" }}
            >
              Treehouse Cafe and Resto
            </h1>
            <p
              className="max-w-[55ch] animate-fade-up leading-relaxed text-white/95 drop-shadow"
              style={{ animationDelay: "450ms" }}
            >
The only tree house cafe in Batam, Back to nature, elevated with elegance, Stunning seaside views & beautiful handcrafted.
            </p>
          </div>
        </section>

        {/* Kartu aksi */}
        <section className="mx-auto grid max-w-[1100px] grid-cols-1 gap-4 p-4 sm:p-6 md:grid-cols-3 md:gap-5">
          <Kartu
            href="/menu"
            ikon={<IkonMenu />}
            judul="Lihat Menu"
            deskripsi="Temukan menu favoritmu dengan rekomendasi terbaik."
            delay={500}
          />
          <Kartu
            href="/review"
            ikon={<IkonBintang />}
            judul="Beri Ulasan / Review"
            deskripsi="Bagikan pengalamanmu di Treehouse."
            delay={650}
          />
          <Kartu
            href="https://www.instagram.com/treehousecafeandresto/"
            ikon={<IkonInstagram />}
            judul="Instagram"
            deskripsi="Ikuti kami di Instagram untuk info terbaru."
            eksternal
            delay={800}
          />
        </section>
      </main>
    </div>
  );
}