"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { API, KUNCI_TOKEN } from "../../lib/api";
import AdminShell from "../../components/AdminShell";

type Statistik = {
  hari: number;
  ringkasan: { total: number; hari_ini: number; periode: number; periode_qr: number; periode_langsung: number };
  harian: { tanggal: string; jumlah: number }[];
  per_jam: { jam: number; jumlah: number }[];
  meja_teratas: { meja: number; jumlah: number }[];
};

function Kartu({ judul, nilai }: { judul: string; nilai: number }) {
  return (
    <div className="kartu p-4">
      <p className="text-sm text-teks-lemah">{judul}</p>
      <p className="text-3xl font-bold text-secondary">{nilai.toLocaleString("id-ID")}</p>
    </div>
  );
}

function Batang({ data, label }: { data: { k: string; n: number }[]; label: (k: string) => string }) {
  const maks = Math.max(1, ...data.map((d) => d.n));
  return (
    <div className="overflow-x-auto">
      <div className="flex h-44 min-w-max items-end gap-1.5">
        {data.map((d) => (
          <div key={d.k} className="flex w-7 flex-col items-center justify-end gap-1" title={`${label(d.k)}: ${d.n}`}>
            <span className="text-xs text-teks-lemah">{d.n || ""}</span>
            <div className="w-full rounded-t bg-primary" style={{ height: `${(d.n / maks) * 120}px`, minHeight: d.n ? 3 : 1 }} />
            <span className="text-xs text-teks-lemah">{label(d.k)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const router = useRouter();
  const [hari, setHari] = useState(7);
  const [data, setData] = useState<Statistik | null>(null);
  const [error, setError] = useState("");

  const keluar = useCallback(() => {
    localStorage.removeItem(KUNCI_TOKEN);
    router.replace("/admin/login");
  }, [router]);

  useEffect(() => {
    const token = localStorage.getItem(KUNCI_TOKEN);
    if (!token) {
      router.replace("/admin/login");
      return;
    }
    fetch(`${API}/api/admin/statistik/?hari=${hari}`, { headers: { Authorization: `Token ${token}` } })
      .then((r) => {
        if (r.status === 401 || r.status === 403) {
          keluar();
          throw new Error("Sesi berakhir.");
        }
        return r.json();
      })
      .then((d: Statistik) => {
        setData(d);
        setError("");
      })
      .catch((e: Error) => setError(e.message));
  }, [hari, router, keluar]);

  const persenQr = data && data.ringkasan.periode ? Math.round((data.ringkasan.periode_qr / data.ringkasan.periode) * 100) : 0;

  return (
    <AdminShell judul="Ringkasan kunjungan">
      <>
        <div className="flex items-center gap-2">
          <span className="text-sm text-teks-lemah">Periode:</span>
          {[7, 14, 30].map((h) => (
            <button key={h} onClick={() => setHari(h)} aria-pressed={hari === h} className="chip">
              {h} hari
            </button>
          ))}
        </div>

        {error && <p className="pesan-error" role="alert">{error}</p>}
        {!data && !error && <p className="text-sm text-teks-lemah" aria-busy="true">Memuat data...</p>}

        {data && (
          <>
            <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Kartu judul="Total kunjungan" nilai={data.ringkasan.total} />
              <Kartu judul="Hari ini" nilai={data.ringkasan.hari_ini} />
              <Kartu judul={`${data.hari} hari terakhir`} nilai={data.ringkasan.periode} />
              <Kartu judul={`Via QR (${persenQr}%)`} nilai={data.ringkasan.periode_qr} />
            </section>

            <section className="kartu p-4">
              <h2 className="mb-3 font-semibold text-secondary">Kunjungan per hari</h2>
              <Batang data={data.harian.map((d) => ({ k: d.tanggal, n: d.jumlah }))} label={(k) => k.slice(8) + "/" + k.slice(5, 7)} />
            </section>

            <section className="kartu p-4">
              <h2 className="mb-3 font-semibold text-secondary">Jam ramai (WIB)</h2>
              <Batang data={data.per_jam.map((d) => ({ k: String(d.jam), n: d.jumlah }))} label={(k) => k.padStart(2, "0")} />
            </section>

            <section className="kartu p-4">
              <h2 className="mb-3 font-semibold text-secondary">Meja paling sering scan</h2>
              {data.meja_teratas.length === 0 ? (
                <p className="text-sm text-teks-lemah">Belum ada data meja.</p>
              ) : (
                <ol className="space-y-1 text-sm">
                  {data.meja_teratas.map((m) => (
                    <li key={m.meja} className="flex justify-between border-b border-garis-muda py-1">
                      <span>Meja {m.meja}</span>
                      <strong>{m.jumlah}</strong>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </>
        )}
      </>
    </AdminShell>
  );
}
