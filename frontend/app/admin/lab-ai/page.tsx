"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import AdminShell, { Angka, kelasInput, kelasKartu, kelasTombol, kelasTombolGaris } from "../../components/AdminShell";
import { panggilAdmin } from "../../lib/adminApi";
import { labelAlergen } from "../../lib/menu";

/* ---------- Tipe data dari /api/admin/lab-ai/ ---------- */

type MetrikKelas = { precision: number; recall: number; f1: number; jumlah: number };
type Pembanding = { metode: string; akurasi: number; f1_makro: number; recall_negatif: number; catatan: string };
type HasilSentimen = {
  model: string;
  dilatih_pada: string;
  durasi_detik: number;
  data: { sumber: string; latih: number; uji: number; sebaran_latih: Record<string, number> };
  fitur: { jenis: string; jumlah: number };
  metrik: { akurasi: number; f1_makro: number; akurasi_latih?: number; per_kelas: Record<string, MetrikKelas>; confusion: number[][] };
  pembanding: Pembanding[];
  kelas: string[];
};
type StatusLatih = { status: "belum" | "siap" | "melatih" | "gagal"; log: string[] };
type AturanPakar = { kode: string; cuaca: string; suhu: string; cf: number; teks: string; waktu?: string };
type Ringkasan = {
  sentimen: { nama: string; teknik: string; materi: string; latih: StatusLatih; hasil: HasilSentimen | null; ulasan_per_metode: Record<string, number> };
  pakar: {
    nama: string;
    teknik: string;
    materi: string;
    aturan_admin: { total: number; aktif: number };
    aturan_pakar: AturanPakar[];
    cakupan: { konteks: number; berhasil: number };
  };
  cbf: {
    nama: string;
    teknik: string;
    materi: string;
    menu: number;
    fitur: number;
    evaluasi: Record<string, number | string>[];
    catatan_evaluasi: string;
  };
  chatbox: { nama: string; teknik: string; materi: string; penyedia: string; status: string; konsep: number; kosakata: number };
  menu: { id: number; nama: string; kategori: string; alergen: string[] }[];
};
type HasilCoba = {
  label: string;
  metode: "ml" | "kamus" | "rating";
  keyakinan: number | null;
  probabilitas: Record<string, number> | null;
  prob_teks: Record<string, number> | null;
  topik: string[];
  kamus: string;
  teks_bersih: string | null;
  kata_berpengaruh: { kata: string; bobot: number }[];
};
type HasilUjiAsisten = {
  kasus: number;
  lulus: number;
  ketepatan_menu: number;
  menu_dinilai: number;
  rata_ms: number;
  hasil: { kalimat: string; diuji: string; lulus: boolean; maksud: string; pemahaman: string[]; menu: { nama: string; tepat: boolean }[]; ms: number }[];
};
type CobaAsisten = {
  balasan: string;
  maksud: string;
  bahasa: string;
  grup: { ringkas: string }[];
  harga: { maks: number; min: number; murah: boolean };
  alergi: string[];
  koreksi: Record<string, string>;
  kata_asing: string[];
  menu_disebut: string[];
  menu: { nama: string; harga: number; alasan: string; kecocokan: number | null }[];
  waktu_ms: number;
};
type Langkah = { kode: string; teks: string; cf: number; sebelum: number; sesudah: number };
type Penjelasan = {
  cuaca: string | null;
  waktu: string;
  menu: { id: number; nama: string };
  langkah: Langkah[];
  cf: number;
  kecocokan: number;
  peringkat: number;
  jumlah_kandidat: number;
  terpilih: boolean;
};

const persen = (x: number) => `${(x * 100).toFixed(1).replace(".", ",")}%`;
const angka = (x: number) => x.toFixed(3).replace(".", ",");
const LABEL_KELAS: Record<string, string> = { negatif: "Negatif", netral: "Netral", positif: "Positif" };
const GAYA_KELAS: Record<string, string> = {
  positif: "bg-primary-muda text-secondary",
  netral: "bg-krem text-teks-lemah border border-garis-muda",
  negatif: "bg-error-muda text-error",
};

export default function LabAI() {
  const [data, setData] = useState<Ringkasan | null>(null);
  const [error, setError] = useState("");

  const muat = useCallback(() => {
    panggilAdmin<Ringkasan>("/api/admin/lab-ai/")
      .then((d) => {
        setData(d);
        setError("");
      })
      .catch((e: Error) => setError(e.message));
  }, []);
  useEffect(muat, [muat]);

  return (
    <AdminShell judul="Lab AI">
      <p className="max-w-3xl text-sm text-teks-lemah">
        Semua model di halaman ini dibangun dan dijalankan di server Treehouse sendiri, tanpa layanan AI luar. Chatbox juga
        memakai asisten buatan sendiri; LLM pihak ketiga hanya cadangan opsional untuk kalimat yang tidak dipahami.
      </p>
      {error && <p className="pesan-error" role="alert">{error}</p>}
      {!data && !error && <p className="text-sm text-teks-lemah" aria-busy="true">Memuat model...</p>}
      {data && (
        <>
          <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Ringkasan model">
            <KartuModel
              nama={data.sentimen.nama}
              teknik={data.sentimen.teknik}
              materi={data.sentimen.materi}
              status={data.sentimen.hasil ? `F1 ${angka(data.sentimen.hasil.metrik.f1_makro)}` : "Belum dilatih"}
              href="#sentimen"
              buatan
            />
            <KartuModel
              nama={data.pakar.nama}
              teknik={data.pakar.teknik}
              materi={data.pakar.materi}
              status={`${data.pakar.aturan_admin.aktif} aturan admin + ${data.pakar.aturan_pakar.length} aturan pakar`}
              href="#pakar"
              buatan
            />
            <KartuModel
              nama={data.cbf.nama}
              teknik={data.cbf.teknik}
              materi={data.cbf.materi}
              status={`${data.cbf.menu} menu, ${data.cbf.fitur} fitur`}
              href="#cbf"
              buatan
            />
            <KartuModel
              nama={data.chatbox.nama}
              teknik={data.chatbox.teknik}
              materi={data.chatbox.materi}
              status={`${data.chatbox.konsep} konsep menu, ${data.chatbox.kosakata} kata`}
              href="#asisten"
              buatan
            />
          </section>

          <BagianSentimen data={data} onSelesai={muat} />
          <BagianPakar data={data} />
          <BagianCBF data={data} />
          <BagianAsisten data={data} />
        </>
      )}
    </AdminShell>
  );
}

function KartuModel(p: { nama: string; teknik: string; materi: string; status: string; href: string; buatan?: boolean }) {
  return (
    <a href={p.href} className="kartu kartu-klik flex flex-col gap-2 p-4">
      <span className={`badge ${p.buatan ? "" : "badge-netral"}`}>{p.buatan ? "Dibuat sendiri" : "Memakai API (opsional)"}</span>
      <span className="font-semibold text-secondary">{p.nama}</span>
      <span className="text-sm text-teks-lemah">{p.teknik}</span>
      <span className="mt-auto pt-2 text-sm font-semibold text-primary-hover">{p.status}</span>
      <span className="text-xs text-teks-lemah">{p.materi}</span>
    </a>
  );
}

function JudulBagian({ id, judul, sub }: { id: string; judul: string; sub: string }) {
  return (
    <div id={id} className="scroll-mt-24 pt-4">
      <h2 className="judul-bagian">{judul}</h2>
      <p className="mt-1 max-w-3xl text-sm text-teks-lemah">{sub}</p>
    </div>
  );
}

/* ---------- 1. Sentimen (machine learning) ---------- */

function BagianSentimen({ data, onSelesai }: { data: Ringkasan; onSelesai: () => void }) {
  const h = data.sentimen.hasil;
  const [status, setStatus] = useState<StatusLatih>(data.sentimen.latih);
  const [pesan, setPesan] = useState("");
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const pantau = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    timer.current = setInterval(async () => {
      try {
        const s = await panggilAdmin<StatusLatih>("/api/admin/lab-ai/sentimen/status/");
        setStatus(s);
        if (s.status !== "melatih") {
          if (timer.current) clearInterval(timer.current);
          onSelesai();
        }
      } catch {
        if (timer.current) clearInterval(timer.current);
      }
    }, 1500);
  }, [onSelesai]);

  useEffect(() => {
    if (data.sentimen.latih.status === "melatih") pantau();
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [data.sentimen.latih.status, pantau]);

  const latih = async () => {
    setPesan("");
    try {
      const s = await panggilAdmin<StatusLatih>("/api/admin/lab-ai/sentimen/latih/", { method: "POST" });
      setStatus(s);
      pantau();
    } catch (e) {
      setPesan((e as Error).message);
    }
  };

  const melatih = status.status === "melatih";

  return (
    <section className="space-y-4" aria-labelledby="judul-sentimen">
      <JudulBagian
        id="sentimen"
        judul="Analisis sentimen ulasan (machine learning)"
        sub="Supervised learning: ulasan berbahasa Indonesia berlabel → Sastrawi (stemming) → penanganan negasi → TF-IDF unigram + bigram → Naive Bayes dan Logistic Regression dibandingkan, yang terbaik dipakai."
      />

      <div className={`${kelasKartu} flex flex-wrap items-center gap-3`}>
        <div className="min-w-0 flex-1">
          {h ? (
            <p className="text-sm">
              Model <b>{h.model}</b> dilatih {new Date(h.dilatih_pada).toLocaleString("id-ID")} dalam {h.durasi_detik} detik, dari{" "}
              {h.data.latih.toLocaleString("id-ID")} ulasan latih ({h.data.sumber}), diuji pada {h.data.uji.toLocaleString("id-ID")} ulasan
              yang tidak pernah dilihat model.
            </p>
          ) : (
            <p className="text-sm">
              Model belum dilatih. Sementara ini ulasan dianalisis dengan kamus kata. Latihan mengunduh dataset SmSA (±2,4 MB) lalu
              berjalan sekitar 10–30 detik.
            </p>
          )}
          {status.status === "gagal" && <p className="pesan-error mt-2">Latihan gagal. Lihat catatan di bawah.</p>}
          {pesan && <p className="pesan-error mt-2">{pesan}</p>}
        </div>
        <button onClick={latih} disabled={melatih} aria-busy={melatih} className={kelasTombol}>
          {melatih ? "Sedang melatih..." : h ? "Latih ulang model" : "Latih model sekarang"}
        </button>
        {(melatih || status.status === "gagal") && status.log.length > 0 && (
          <pre className="w-full overflow-x-auto rounded-tombol bg-teks p-3 text-xs leading-relaxed text-white" aria-live="polite">
            {status.log.join("\n")}
          </pre>
        )}
      </div>

      {h && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Angka judul="Akurasi (data uji)" nilai={persen(h.metrik.akurasi)} catatan={h.metrik.akurasi_latih ? `data latih ${persen(h.metrik.akurasi_latih)}` : undefined} />
            <Angka judul="F1 makro" nilai={angka(h.metrik.f1_makro)} catatan="rata-rata F1 tiga kelas" />
            <Angka judul="Recall negatif" nilai={persen(h.metrik.per_kelas.negatif.recall)} catatan="keluhan yang tertangkap" />
            <Angka judul="Fitur" nilai={h.fitur.jumlah.toLocaleString("id-ID")} catatan={h.fitur.jenis} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className={kelasKartu}>
              <h3 className="font-semibold text-secondary">Dibandingkan dengan metode lain</h3>
              <p className="mt-1 text-sm text-teks-lemah">Semua diuji pada data uji yang sama (Pertemuan 6: selalu bandingkan dengan baseline).</p>
              <div className="mt-3 space-y-3">
                {h.pembanding.map((p) => (
                  <div key={p.metode}>
                    <div className="flex justify-between gap-2 text-sm">
                      <span className={p.catatan ? "font-semibold" : ""}>
                        {p.metode}
                        {p.catatan && <span className="badge ml-2">{p.catatan}</span>}
                      </span>
                      <span className="tabular-nums">F1 {angka(p.f1_makro)} · akurasi {persen(p.akurasi)}</span>
                    </div>
                    <div className="mt-1 h-3 overflow-hidden rounded-full bg-primary-muda">
                      <div className={`h-full rounded-full ${p.catatan ? "bg-primary" : "bg-garis"}`} style={{ width: `${p.f1_makro * 100}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className={kelasKartu}>
              <h3 className="font-semibold text-secondary">Confusion matrix</h3>
              <p className="mt-1 text-sm text-teks-lemah">Baris = label sebenarnya, kolom = tebakan model. Diagonal = tebakan benar.</p>
              <ConfusionMatrix kelas={h.kelas} matriks={h.metrik.confusion} />
            </div>
          </div>

          <div className={`${kelasKartu} overflow-x-auto`}>
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-teks-lemah">
                  <th className="py-2 pr-3 font-medium">Kelas</th>
                  <th className="py-2 pr-3 text-right font-medium">Precision</th>
                  <th className="py-2 pr-3 text-right font-medium">Recall</th>
                  <th className="py-2 pr-3 text-right font-medium">F1</th>
                  <th className="py-2 text-right font-medium">Jumlah uji</th>
                </tr>
              </thead>
              <tbody>
                {h.kelas.map((k) => (
                  <tr key={k} className="border-t border-garis-muda">
                    <td className="py-2 pr-3">{LABEL_KELAS[k]}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{angka(h.metrik.per_kelas[k].precision)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{angka(h.metrik.per_kelas[k].recall)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{angka(h.metrik.per_kelas[k].f1)}</td>
                    <td className="py-2 text-right tabular-nums">{h.metrik.per_kelas[k].jumlah}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <CobaSentimen />
    </section>
  );
}

function ConfusionMatrix({ kelas, matriks }: { kelas: string[]; matriks: number[][] }) {
  const maks = Math.max(1, ...matriks.flat());
  return (
    <div className="mt-3 overflow-x-auto">
      <table className="text-sm">
        <thead>
          <tr>
            <th className="p-1" />
            {kelas.map((k) => (
              <th key={k} className="p-1 text-center text-xs font-medium text-teks-lemah">
                Tebak {LABEL_KELAS[k].toLowerCase()}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {kelas.map((asli, i) => (
            <tr key={asli}>
              <th className="p-1 pr-2 text-right text-xs font-medium text-teks-lemah">Asli {LABEL_KELAS[asli].toLowerCase()}</th>
              {matriks[i].map((n, j) => {
                const kuat = n / maks;
                return (
                  <td key={j} className="p-1">
                    <div
                      className={`grid h-14 w-20 place-items-center rounded-tombol font-semibold tabular-nums ${kuat > 0.45 ? "text-white" : "text-teks"} ${i === j ? "" : "outline outline-1 outline-garis-muda"}`}
                      style={{ background: i === j ? `rgb(63 122 76 / ${0.15 + kuat * 0.85})` : `rgb(198 40 40 / ${Math.min(0.6, kuat * 3)})` }}
                    >
                      {n}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CobaSentimen() {
  const [teks, setTeks] = useState("Makanannya enak tapi pelayanannya lama banget");
  const [rating, setRating] = useState(3);
  const [hasil, setHasil] = useState<HasilCoba | null>(null);
  const [sibuk, setSibuk] = useState(false);
  const [error, setError] = useState("");

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    setSibuk(true);
    setError("");
    try {
      setHasil(await panggilAdmin<HasilCoba>("/api/admin/lab-ai/sentimen/coba/", { method: "POST", body: JSON.stringify({ teks, rating }) }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSibuk(false);
    }
  };

  return (
    <form onSubmit={kirim} className={`${kelasKartu} space-y-3`}>
      <h3 className="font-semibold text-secondary">Coba model dengan ulasan sendiri</h3>
      <label className="label">
        Ulasan
        <textarea value={teks} onChange={(e) => setTeks(e.target.value.slice(0, 1000))} rows={2} className={`${kelasInput} mt-1 resize-none`} />
      </label>
      <div className="flex flex-wrap items-end gap-3">
        <label className="label">
          Bintang
          <select value={rating} onChange={(e) => setRating(Number(e.target.value))} className={`${kelasInput} mt-1 w-28`}>
            {[5, 4, 3, 2, 1].map((b) => (
              <option key={b} value={b}>{`${b} ★`}</option>
            ))}
          </select>
        </label>
        <button disabled={sibuk || !teks.trim()} aria-busy={sibuk} className={kelasTombol}>
          {sibuk ? "Menganalisis..." : "Analisis"}
        </button>
      </div>
      {error && <p className="pesan-error">{error}</p>}
      {hasil && (
        <div className="space-y-3 border-t border-garis-muda pt-3" aria-live="polite">
          <p className="flex flex-wrap items-center gap-2 text-sm">
            Hasil:
            <span className={`rounded-full px-2.5 py-0.5 text-sm font-semibold ${GAYA_KELAS[hasil.label]}`}>{LABEL_KELAS[hasil.label]}</span>
            <span className="text-teks-lemah">
              {hasil.metode === "ml" ? `model ML, yakin ${Math.round((hasil.keyakinan ?? 0) * 100)}%` : hasil.metode === "kamus" ? "kamus kata (model belum dilatih)" : "dari bintang"}
            </span>
            <span className="text-teks-lemah">· metode kamus lama: {LABEL_KELAS[hasil.kamus]}</span>
          </p>
          {hasil.probabilitas && (
            <div className="grid gap-2 sm:grid-cols-3">
              {(["negatif", "netral", "positif"] as const).map((k) => (
                <div key={k} className="text-sm">
                  <div className="flex justify-between">
                    <span>{LABEL_KELAS[k]}</span>
                    <span className="tabular-nums">{Math.round((hasil.probabilitas?.[k] ?? 0) * 100)}%</span>
                  </div>
                  <div className="mt-1 h-2.5 overflow-hidden rounded-full bg-primary-muda">
                    <div className={`h-full rounded-full ${k === "negatif" ? "bg-error" : k === "positif" ? "bg-primary" : "bg-garis"}`} style={{ width: `${(hasil.probabilitas?.[k] ?? 0) * 100}%` }} />
                  </div>
                  {hasil.prob_teks && <span className="text-xs text-teks-lemah">dari teks saja {Math.round((hasil.prob_teks[k] ?? 0) * 100)}%</span>}
                </div>
              ))}
            </div>
          )}
          {hasil.teks_bersih && (
            <p className="text-sm">
              <span className="text-teks-lemah">Setelah pra-pemrosesan: </span>
              <code className="rounded bg-krem px-1.5 py-0.5">{hasil.teks_bersih}</code>
            </p>
          )}
          {hasil.kata_berpengaruh.length > 0 && (
            <p className="flex flex-wrap items-center gap-1.5 text-sm">
              <span className="text-teks-lemah">Kata yang paling mendorong ke “{LABEL_KELAS[hasil.label].toLowerCase()}”:</span>
              {hasil.kata_berpengaruh.map((k) => (
                <span key={k.kata} className="badge">{k.kata.replace(/_/g, " ")}</span>
              ))}
            </p>
          )}
          {hasil.topik.length > 0 && <p className="text-sm text-teks-lemah">Topik: {hasil.topik.join(", ")}</p>}
        </div>
      )}
    </form>
  );
}

/* ---------- 2. Sistem pakar (certainty factor) ---------- */

const CUACA = [
  { id: "sekarang", label: "Cuaca sekarang" },
  { id: "cerah", label: "Cerah" },
  { id: "berawan", label: "Berawan" },
  { id: "hujan", label: "Hujan" },
  { id: "panas", label: "Panas" },
  { id: "", label: "Tidak diketahui" },
];
const WAKTU = [
  { id: "pagi", label: "Pagi" },
  { id: "siang", label: "Siang" },
  { id: "sore", label: "Sore" },
  { id: "malam", label: "Malam" },
];

function BagianPakar({ data }: { data: Ringkasan }) {
  const p = data.pakar;
  const [cari, setCari] = useState("");
  const [menuId, setMenuId] = useState<number | "">("");
  const [cuaca, setCuaca] = useState("hujan");
  const [waktu, setWaktu] = useState("malam");
  const [hasil, setHasil] = useState<Penjelasan | null>(null);
  const [error, setError] = useState("");

  const pilihan = useMemo(() => {
    const k = cari.trim().toLowerCase();
    return data.menu.filter((m) => !k || m.nama.toLowerCase().includes(k)).slice(0, 60);
  }, [cari, data.menu]);

  const jelaskan = async (e: FormEvent) => {
    e.preventDefault();
    if (!menuId) return;
    setError("");
    try {
      setHasil(await panggilAdmin<Penjelasan>(`/api/admin/lab-ai/jelaskan/?menu=${menuId}&cuaca=${cuaca}&waktu=${waktu}`));
    } catch (err) {
      setHasil(null);
      setError((err as Error).message);
    }
  };

  return (
    <section className="space-y-4">
      <JudulBagian
        id="pakar"
        judul="Sistem pakar rekomendasi (certainty factor)"
        sub="Forward chaining: fakta cuaca dan waktu menyalakan aturan, setiap aturan memberi bukti ber-CF untuk sebuah menu, lalu CF digabung dengan rumus MYCIN. Menu dengan CF tertinggi direkomendasikan, dengan aturan variasi."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <Angka judul="Aturan dari admin (aktif)" nilai={p.aturan_admin.aktif} catatan={`${p.aturan_admin.total} total, bisa diubah di Aturan rekomendasi`} />
        <Angka judul="Aturan pakar bawaan" nilai={p.aturan_pakar.length} catatan="suhu menu vs cuaca, menu vs waktu" />
        <Angka
          judul="Cakupan konteks"
          nilai={`${p.cakupan.berhasil}/${p.cakupan.konteks}`}
          catatan="kombinasi cuaca × waktu yang menghasilkan rekomendasi"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className={`${kelasKartu} overflow-x-auto`}>
          <h3 className="font-semibold text-secondary">Basis pengetahuan bawaan</h3>
          <p className="mt-1 text-sm text-teks-lemah">CF negatif berarti bukti yang menurunkan keyakinan.</p>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="text-left text-teks-lemah">
                <th className="py-1.5 pr-2 font-medium">Kode</th>
                <th className="py-1.5 pr-2 font-medium">JIKA</th>
                <th className="py-1.5 pr-2 font-medium">MAKA</th>
                <th className="py-1.5 text-right font-medium">CF</th>
              </tr>
            </thead>
            <tbody>
              {p.aturan_pakar.map((a) => (
                <tr key={a.kode} className="border-t border-garis-muda">
                  <td className="py-1.5 pr-2 font-mono text-xs">{a.kode}</td>
                  <td className="py-1.5 pr-2">{a.waktu ? `waktu ${a.waktu}, ${a.suhu}` : `cuaca ${a.cuaca}, menu ${a.suhu}`}</td>
                  <td className="py-1.5 pr-2 text-teks-lemah">{a.teks}</td>
                  <td className={`py-1.5 text-right tabular-nums font-semibold ${a.cf < 0 ? "text-error" : "text-primary-hover"}`}>
                    {a.cf > 0 ? "+" : ""}
                    {a.cf.toFixed(2).replace(".", ",")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form onSubmit={jelaskan} className={`${kelasKartu} space-y-3`}>
          <h3 className="font-semibold text-secondary">Kenapa menu ini (tidak) direkomendasikan?</h3>
          <label className="label">
            Cari menu
            <input value={cari} onChange={(e) => setCari(e.target.value)} placeholder="Ketik nama menu" className={`${kelasInput} mt-1`} />
          </label>
          <label className="label">
            Menu
            <select value={menuId} onChange={(e) => setMenuId(e.target.value ? Number(e.target.value) : "")} className={`${kelasInput} mt-1`}>
              <option value="">Pilih menu ({pilihan.length})</option>
              {pilihan.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.nama}
                  {m.alergen.length ? ` · ${m.alergen.map(labelAlergen).join(", ")}` : ""}
                </option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="label">
              Cuaca
              <select value={cuaca} onChange={(e) => setCuaca(e.target.value)} className={`${kelasInput} mt-1`}>
                {CUACA.map((c) => (
                  <option key={c.id} value={c.id}>{c.label}</option>
                ))}
              </select>
            </label>
            <label className="label">
              Waktu
              <select value={waktu} onChange={(e) => setWaktu(e.target.value)} className={`${kelasInput} mt-1`}>
                {WAKTU.map((w) => (
                  <option key={w.id} value={w.id}>{w.label}</option>
                ))}
              </select>
            </label>
          </div>
          <button disabled={!menuId} className={kelasTombol}>
            Jelaskan
          </button>
          {error && <p className="pesan-error">{error}</p>}
        </form>
      </div>

      {hasil && <TabelPenjelasan h={hasil} />}
    </section>
  );
}

function TabelPenjelasan({ h }: { h: Penjelasan }) {
  return (
    <div className={`${kelasKartu} space-y-3 overflow-x-auto`} aria-live="polite">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h3 className="font-semibold text-secondary">{h.menu.nama}</h3>
        <span className="text-sm text-teks-lemah">
          cuaca {h.cuaca ?? "tidak diketahui"}, waktu {h.waktu}
        </span>
      </div>
      {h.langkah.length === 0 ? (
        <p className="text-sm text-teks-lemah">Tidak ada aturan yang menyala untuk menu ini pada kondisi tersebut, jadi CF-nya 0.</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-teks-lemah">
              <th className="py-1.5 pr-2 font-medium">Langkah</th>
              <th className="py-1.5 pr-2 font-medium">Aturan yang menyala</th>
              <th className="py-1.5 pr-2 text-right font-medium">CF bukti</th>
              <th className="py-1.5 text-right font-medium">CF gabungan</th>
            </tr>
          </thead>
          <tbody>
            {h.langkah.map((l, i) => (
              <tr key={i} className="border-t border-garis-muda">
                <td className="py-1.5 pr-2 tabular-nums">{i + 1}</td>
                <td className="py-1.5 pr-2">
                  <span className="font-mono text-xs text-teks-lemah">{l.kode}</span> {l.teks}
                </td>
                <td className={`py-1.5 pr-2 text-right tabular-nums ${l.cf < 0 ? "text-error" : ""}`}>{angka(l.cf)}</td>
                <td className="py-1.5 text-right tabular-nums">
                  {angka(l.sebelum)} → <b>{angka(l.sesudah)}</b>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="text-sm">
        CF akhir <b>{angka(h.cf)}</b> → ditampilkan ke tamu sebagai <b>{h.kecocokan}% cocok</b>. Peringkat {h.peringkat} dari{" "}
        {h.jumlah_kandidat} menu.{" "}
        {h.terpilih ? (
          <span className="badge">Masuk 5 rekomendasi</span>
        ) : (
          <span className="badge badge-netral">Tidak masuk 5 rekomendasi</span>
        )}
      </p>
      <p className="text-xs text-teks-lemah">Rumus: CF₁ + CF₂ × (1 − CF₁) bila keduanya positif; tanda berbeda: (CF₁ + CF₂) / (1 − min(|CF₁|, |CF₂|)).</p>
    </div>
  );
}

/* ---------- 3. Content-based filtering ---------- */

function BagianCBF({ data }: { data: Ringkasan }) {
  const c = data.cbf;
  const kolom = c.evaluasi.length ? Object.keys(c.evaluasi[0]).filter((k) => k !== "metode") : [];
  return (
    <section className="space-y-4 pb-8">
      <JudulBagian
        id="cbf"
        judul="Rekomendasi personal & menu mirip (content-based filtering)"
        sub="Ciri tiap menu (tag, kelompok, suhu, rentang harga, deskripsi) diubah jadi vektor TF-IDF. Profil selera tamu = rata-rata vektor menu yang ia sukai dikurangi sebagian yang tidak disukai; menu termirip (cosine similarity) disarankan, digabung 60/40 dengan skor sistem pakar."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <Angka judul="Menu dalam model" nilai={c.menu} catatan="dibangun ulang otomatis saat menu berubah" />
        <Angka judul="Fitur TF-IDF" nilai={c.fitur} />
        <Angka judul="Bobot hybrid" nilai="60 / 40" catatan="selera (CBF) / sistem pakar" />
      </div>
      {c.evaluasi.length > 0 && (
        <div className={`${kelasKartu} overflow-x-auto`}>
          <h3 className="font-semibold text-secondary">Hasil evaluasi top-5</h3>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="text-left text-teks-lemah">
                <th className="py-1.5 pr-2 font-medium">Metode</th>
                {kolom.map((k) => (
                  <th key={k} className="py-1.5 pr-2 text-right font-medium">{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {c.evaluasi.map((r) => (
                <tr key={String(r.metode)} className={`border-t border-garis-muda ${r.metode === "CBF" ? "bg-primary-muda font-semibold" : ""}`}>
                  <td className="py-1.5 pr-2">{String(r.metode)}</td>
                  {kolom.map((k) => (
                    <td key={k} className="py-1.5 pr-2 text-right tabular-nums">{angka(Number(r[k]))}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-teks-lemah">{c.catatan_evaluasi}</p>
        </div>
      )}
    </section>
  );
}

/* ---------- 4. Asisten menu (chatbox) ---------- */

function BagianAsisten({ data }: { data: Ringkasan }) {
  const [uji, setUji] = useState<HasilUjiAsisten | null>(null);
  const [sibuk, setSibuk] = useState(false);
  const [error, setError] = useState("");

  const ambil = useCallback(
    () =>
      panggilAdmin<HasilUjiAsisten>("/api/admin/lab-ai/asisten/")
        .then((d) => {
          setUji(d);
          setError("");
        })
        .catch((e: Error) => setError(e.message)),
    []
  );
  useEffect(() => {
    ambil();
  }, [ambil]);
  const jalankan = () => {
    setSibuk(true);
    ambil().finally(() => setSibuk(false));
  };

  return (
    <section className="space-y-4" aria-label="Asisten menu">
      <JudulBagian
        id="asisten"
        judul="Asisten menu (chatbox)"
        sub="NLU buatan sendiri: normalisasi slang, koreksi salah ketik, negasi (“tanpa susu”), harga, alergi, dan konteks percakapan. Jenis menu yang diminta jadi syarat wajib, lalu diurutkan sistem pakar (cuaca + waktu), CBF (selera tamu), dan kemiripan teks."
      />
      <div className="grid gap-3 sm:grid-cols-3">
        <Angka judul="Kasus uji lulus" nilai={uji ? `${uji.lulus}/${uji.kasus}` : "…"} />
        <Angka judul="Ketepatan menu" nilai={uji ? persen(uji.ketepatan_menu) : "…"} />
        <Angka judul="Rata-rata per pesan" nilai={uji ? `${uji.rata_ms.toLocaleString("id-ID")} ms` : "…"} />
      </div>
      {error && <p className="pesan-error" role="alert">{error}</p>}
      <CobaAsistenForm />
      {uji && (
        <div className={`${kelasKartu} overflow-x-auto`}>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-secondary">Uji otomatis terhadap menu di database</h3>
            <button type="button" onClick={jalankan} disabled={sibuk} aria-busy={sibuk} className={kelasTombolGaris}>
              {sibuk ? "Menguji..." : "Jalankan ulang"}
            </button>
          </div>
          <p className="mb-2 text-sm text-teks-lemah">
            Lulus = setiap menu yang keluar memenuhi syarat kalimat tamu ({uji.menu_dinilai} menu dinilai). Contoh: “kopi” hanya boleh
            mengeluarkan kopi.
          </p>
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="text-left text-teks-lemah">
                <th className="py-1.5 pr-2 font-medium">Kalimat tamu</th>
                <th className="py-1.5 pr-2 font-medium">Yang diuji</th>
                <th className="py-1.5 pr-2 font-medium">Dipahami</th>
                <th className="py-1.5 pr-2 font-medium">Menu yang keluar</th>
                <th className="py-1.5 font-medium">Hasil</th>
              </tr>
            </thead>
            <tbody>
              {uji.hasil.map((h) => (
                <tr key={h.kalimat} className="border-t border-garis-muda align-top">
                  <td className="py-1.5 pr-2 font-medium">“{h.kalimat}”</td>
                  <td className="py-1.5 pr-2 text-teks-lemah">{h.diuji}</td>
                  <td className="py-1.5 pr-2">{h.pemahaman.length ? h.pemahaman.join(" · ") : h.maksud}</td>
                  <td className="py-1.5 pr-2">
                    {h.menu.length === 0 ? (
                      <span className="text-teks-lemah">–</span>
                    ) : (
                      h.menu.map((m, i) => (
                        <span key={m.nama} className={m.tepat ? "" : "font-semibold text-error"}>
                          {m.nama}
                          {m.tepat ? "" : " ✗"}
                          {i < h.menu.length - 1 ? ", " : ""}
                        </span>
                      ))
                    )}
                  </td>
                  <td className="py-1.5">
                    <span className={`badge ${h.lulus ? "" : "badge-error"}`}>{h.lulus ? "Lulus" : "Gagal"}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-sm text-teks-lemah">
        LLM cadangan saat ini: <strong>{data.chatbox.penyedia}</strong>. Diatur di{" "}
        <Link href="/admin/pengaturan" className="text-primary-hover underline">Pengaturan</Link>. LLM hanya menerjemahkan kalimat yang
        tidak dipahami menjadi konsep menu; pemilihan menu tetap oleh asisten ini.
      </p>
      <button type="button" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} className={kelasTombolGaris}>
        Kembali ke atas
      </button>
    </section>
  );
}

function CobaAsistenForm() {
  const [teks, setTeks] = useState("es kopi tanpa susu di bawah 40rb");
  const [hasil, setHasil] = useState<CobaAsisten | null>(null);
  const [sibuk, setSibuk] = useState(false);
  const [error, setError] = useState("");

  const kirim = async (e: FormEvent) => {
    e.preventDefault();
    setSibuk(true);
    setError("");
    try {
      setHasil(await panggilAdmin<CobaAsisten>("/api/admin/lab-ai/asisten/coba/", { method: "POST", body: JSON.stringify({ pesan: teks }) }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSibuk(false);
    }
  };

  const baris: [string, string][] = hasil
    ? ([
        ["Maksud", hasil.maksud],
        ["Permintaan", hasil.grup.map((g) => g.ringkas).join(" + ")],
        ["Harga", hasil.harga.maks || hasil.harga.min ? `${hasil.harga.min ? `≥ Rp${hasil.harga.min.toLocaleString("id-ID")} ` : ""}${hasil.harga.maks ? `≤ Rp${hasil.harga.maks.toLocaleString("id-ID")}` : ""}` : hasil.harga.murah ? "termurah dulu" : ""],
        ["Alergi", hasil.alergi.map(labelAlergen).join(", ")],
        ["Koreksi ketik", Object.entries(hasil.koreksi).map(([a, b]) => `${a} → ${b}`).join(", ")],
        ["Menu disebut", hasil.menu_disebut.join(", ")],
        ["Kata tak dikenal", hasil.kata_asing.join(", ")],
        ["Bahasa", hasil.bahasa === "en" ? "Inggris" : "Indonesia"],
      ] as [string, string][]).filter(([, v]) => v)
    : [];

  return (
    <form onSubmit={kirim} className={`${kelasKartu} space-y-3`}>
      <h3 className="font-semibold text-secondary">Coba asisten: lihat apa yang dipahami</h3>
      <div className="flex flex-wrap gap-2">
        <input value={teks} onChange={(e) => setTeks(e.target.value.slice(0, 300))} aria-label="Kalimat tamu" className={`${kelasInput} min-w-0 flex-1`} />
        <button disabled={sibuk || !teks.trim()} aria-busy={sibuk} className={kelasTombol}>
          {sibuk ? "Memproses..." : "Proses"}
        </button>
      </div>
      {error && <p className="pesan-error">{error}</p>}
      {hasil && (
        <div className="grid gap-4 border-t border-garis-muda pt-3 md:grid-cols-2" aria-live="polite">
          <dl className="space-y-1 text-sm">
            {baris.map(([k, v]) => (
              <div key={k} className="flex gap-2">
                <dt className="w-32 shrink-0 text-teks-lemah">{k}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
            <div className="flex gap-2">
              <dt className="w-32 shrink-0 text-teks-lemah">Waktu proses</dt>
              <dd className="font-medium">{hasil.waktu_ms.toLocaleString("id-ID")} ms</dd>
            </div>
          </dl>
          <div className="space-y-2 text-sm">
            <p className="rounded-kartu border border-garis-muda bg-white px-3 py-2">{hasil.balasan}</p>
            <ol className="space-y-1">
              {hasil.menu.map((m, i) => (
                <li key={m.nama} className="flex flex-wrap gap-x-2">
                  <span className="font-semibold">{i + 1}. {m.nama}</span>
                  <span className="text-primary-hover">Rp{m.harga.toLocaleString("id-ID")}</span>
                  {m.kecocokan != null && m.kecocokan > 0 && <span className="text-secondary">{m.kecocokan}% cocok</span>}
                  {m.alasan && <span className="w-full text-xs text-teks-lemah">{m.alasan}</span>}
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </form>
  );
}
