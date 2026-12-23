import { API } from "./api";

export type Varian = { nama: string; harga: number };
export type Menu = {
  id: number;
  nama: string;
  kategori: string;
  subkategori: string;
  deskripsi: string;
  harga: number;
  varian: Varian[];
  foto: string | null;
  suhu: "hangat" | "dingin" | "fleksibel" | "netral";
  tag: string[];
  alergen: string[];
  beralkohol: boolean;
  best_seller: boolean;
  tersedia: boolean;
  suka: number;
  tidak_suka: number;
};

export const rupiah = (n: number) => "Rp" + n.toLocaleString("id-ID");

/* ID acak per browser untuk like/dislike (bukan data pribadi). */
export function idPemilih(): string {
  try {
    let id = localStorage.getItem("pemilih_id");
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem("pemilih_id", id);
    }
    return id;
  } catch {
    return "anon-" + Math.random().toString(36).slice(2, 12);
  }
}

const KUNCI_REAKSI = "reaksi_saya";

export function reaksiSaya(): Record<number, 1 | -1> {
  try {
    return JSON.parse(localStorage.getItem(KUNCI_REAKSI) ?? "{}");
  } catch {
    return {};
  }
}

export async function kirimReaksi(menuId: number, nilai: 1 | -1 | 0, kodeMeja: string) {
  const r = await fetch(`${API}/api/menu/${menuId}/reaksi/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nilai, kode: kodeMeja, pemilih: idPemilih() }),
  });
  const d = await r.json();
  if (!r.ok) throw new Error(d.detail ?? "Gagal menyimpan penilaian.");
  try {
    const peta = reaksiSaya();
    if (nilai === 0) delete peta[menuId];
    else peta[menuId] = nilai;
    localStorage.setItem(KUNCI_REAKSI, JSON.stringify(peta));
  } catch {}
  return d as { id: number; suka: number; tidak_suka: number };
}

/* ---------- PLG-06 & PLG-07: content-based filtering ---------- */

export type MenuMirip = Menu & { kemiripan: number };
export type MenuPersonal = Menu & { alasan: string };
export type HasilPersonal = { cold_start: boolean; minimal?: number; jumlah_riwayat?: number; menu: MenuPersonal[] };

/* Menu yang paling mirip dengan menu `id` (dipakai di detail menu). */
export async function ambilMenuMirip(id: number, jumlah = 4, alergi: string[] = []): Promise<MenuMirip[]> {
  const r = await fetch(`${API}/api/menu/${id}/mirip/?jumlah=${jumlah}&alergi=${alergi.join(",")}`);
  if (!r.ok) return [];
  const d = await r.json();
  return d.menu ?? [];
}

/* "Mungkin kamu suka": dari like/dislike browser ini + isi keranjang, digabung dengan cuaca & waktu. */
export async function ambilRekomendasiPersonal(
  kodeMeja: string,
  keranjangIds: number[],
  alergi: string[] = []
): Promise<HasilPersonal | null> {
  const q = new URLSearchParams({
    pemilih: idPemilih(),
    kode: kodeMeja,
    keranjang: keranjangIds.join(","),
    alergi: alergi.join(","),
  });
  const r = await fetch(`${API}/api/rekomendasi/personal/?${q}`);
  return r.ok ? r.json() : null;
}

/* Gambar pengganti kalau menu belum punya foto */
const IKON_SUB: Record<string, string> = {
  "Signature Rettecoffee": "☕",
  "Coffee Hot / Ice": "☕",
  "Manual Brew": "☕",
  Mocktail: "🍹",
  Juice: "🧃",
  "Flavored Blend": "🥤",
  "Flavored Tea": "🍵",
  "Soft Drink": "🥤",
  Beer: "🍺",
  "Beer by Bucket": "🍺",
  Soju: "🍶",
  "Light Bites": "🍟",
  "Taste of Sweetness": "🍰",
  Cigarette: "🚬",
};
const IKON_KAT: Record<string, string> = { makanan: "🍽️", minuman: "🥤", dessert: "🍨", alkohol: "🍸", lainnya: "🛒" };
export const ikonMenu = (m: Pick<Menu, "kategori" | "subkategori">) => IKON_SUB[m.subkategori] ?? IKON_KAT[m.kategori] ?? "🍽️";

/* ---------- P10: alergi tamu (disimpan di browser ini saja) ---------- */

export const ALERGEN = [
  { id: "susu", label: "Susu" },
  { id: "telur", label: "Telur" },
  { id: "kacang", label: "Kacang" },
  { id: "seafood", label: "Seafood" },
  { id: "gluten", label: "Gluten" },
];
export const labelAlergen = (id: string) => ALERGEN.find((a) => a.id === id)?.label ?? id;

const KUNCI_ALERGI = "alergi_saya";
const EVENT_ALERGI = "alergi-berubah";

export function alergiSaya(): string[] {
  try {
    const d = JSON.parse(localStorage.getItem(KUNCI_ALERGI) ?? "[]");
    return Array.isArray(d) ? d.filter((x) => ALERGEN.some((a) => a.id === x)) : [];
  } catch {
    return [];
  }
}

export function simpanAlergi(daftar: string[]) {
  try {
    localStorage.setItem(KUNCI_ALERGI, JSON.stringify(daftar));
  } catch {}
  window.dispatchEvent(new Event(EVENT_ALERGI));
}

export function dengarAlergi(fn: () => void) {
  window.addEventListener(EVENT_ALERGI, fn);
  window.addEventListener("storage", fn);
  return () => {
    window.removeEventListener(EVENT_ALERGI, fn);
    window.removeEventListener("storage", fn);
  };
}

export const amanUntuk = (m: Pick<Menu, "alergen">, alergi: string[]) =>
  !alergi.some((a) => (m.alergen ?? []).includes(a));
