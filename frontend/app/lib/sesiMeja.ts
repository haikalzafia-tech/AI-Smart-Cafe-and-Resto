import { KUNCI_MEJA } from "./api";

export type SesiMeja = { nomor: number; kode: string; sampai: number };

const DURASI_BAWAAN_MS = 1 * 60 * 60 * 1000;

/** `kode` = token sesi dari server (bukan kode QR). Masa berlakunya mengikuti server. */
export function simpanSesi(nomor: number, kode: string, berlakuDetik?: number) {
  // dipotong 1 menit supaya browser menganggap sesi habis sedikit lebih dulu daripada server
  const durasi = berlakuDetik ? Math.max(berlakuDetik - 60, 60) * 1000 : DURASI_BAWAAN_MS;
  const sesi: SesiMeja = { nomor, kode, sampai: Date.now() + durasi };
  try {
    localStorage.setItem(KUNCI_MEJA, JSON.stringify(sesi));
  } catch {}
}

export function ambilSesi(): SesiMeja | null {
  try {
    const mentah = localStorage.getItem(KUNCI_MEJA);
    if (!mentah) return null;
    const sesi = JSON.parse(mentah) as SesiMeja;
    if (!sesi.nomor || Date.now() > sesi.sampai) {
      localStorage.removeItem(KUNCI_MEJA);
      return null;
    }
    return sesi;
  } catch {
    return null;
  }
}