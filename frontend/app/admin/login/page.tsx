"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { API, KUNCI_TOKEN } from "../../lib/api";

export default function LoginAdmin() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function masuk(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/api/admin/login/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail ?? "Gagal masuk.");
      localStorage.setItem(KUNCI_TOKEN, data.token);
      router.push("/admin/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal masuk.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-krem p-4">
      <form onSubmit={masuk} className="kartu w-full max-w-sm space-y-4 p-6 shadow-sm">
        <h1 className="judul-halaman">Login Admin Treehouse</h1>
        <input className="input" placeholder="Username" value={username} onChange={(e) => setUsername(e.target.value)} required />
        <input className="input" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        {error && <p className="pesan-error" role="alert">{error}</p>}
        <button disabled={loading} className="tombol tombol-utama w-full" aria-busy={loading}>
          {loading ? "Memproses..." : "Masuk"}
        </button>
      </form>
    </div>
  );
}
