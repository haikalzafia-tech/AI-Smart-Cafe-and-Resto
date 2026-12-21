/* Font dimuat lewat globals.css (Google Fonts) dan didaftarkan sebagai design token:
   judul = Playfair Display (token --font-judul), teks = Poppins (token --font-sans).
   Tidak memakai next/font supaya tidak bentrok dengan Turbopack saat dipanggil dari halaman client. */
export const judul = { className: "font-judul" };
export const teks = { className: "font-sans" };
