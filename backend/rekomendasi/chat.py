"""Konektor layanan LLM (opsional). Dipakai asisten menu hanya untuk menerjemahkan kalimat yang tidak dipahami
menjadi konsep menu, dan untuk tes koneksi di halaman Pengaturan. Pemilihan menu ada di asisten.py."""

import json
import urllib.error
import urllib.request


def _post_json(url, headers, body, timeout=8):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def panggil_ai(konf, sistem, riwayat):
    """riwayat: list {'peran': 'tamu'|'asisten', 'teks': str}, diakhiri pesan tamu. → teks mentah balasan."""
    model = konf.model_dipakai
    if konf.penyedia == "anthropic":
        pesan = [{"role": "user" if r["peran"] == "tamu" else "assistant", "content": r["teks"]} for r in riwayat]
        d = _post_json(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": konf.api_key, "anthropic-version": "2023-06-01"},
            {"model": model, "max_tokens": 300, "system": sistem, "messages": pesan},
        )
        return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
    if konf.penyedia == "gemini":
        isi = [{"role": "user" if r["peran"] == "tamu" else "model", "parts": [{"text": r["teks"]}]} for r in riwayat]
        d = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": konf.api_key},
            {"systemInstruction": {"parts": [{"text": sistem}]}, "contents": isi,
             "generationConfig": {"maxOutputTokens": 300, "responseMimeType": "application/json"}},
        )
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    if konf.penyedia == "openai":
        pesan = [{"role": "system", "content": sistem}] + [
            {"role": "user" if r["peran"] == "tamu" else "assistant", "content": r["teks"]} for r in riwayat
        ]
        d = _post_json(
            "https://api.openai.com/v1/chat/completions",
            {"Authorization": f"Bearer {konf.api_key}"},
            {"model": model, "messages": pesan, "max_completion_tokens": 300, "response_format": {"type": "json_object"}},
        )
        return d["choices"][0]["message"]["content"]
    raise ValueError("Penyedia AI belum dipilih.")


def pesan_galat_ai(e):
    if isinstance(e, urllib.error.HTTPError):
        try:
            isi = json.loads(e.read().decode("utf-8"))
            detail = isi.get("error", {})
            detail = detail.get("message") if isinstance(detail, dict) else str(detail)
        except Exception:
            detail = ""
        return f"HTTP {e.code}{': ' + detail if detail else ''}"[:250]
    return (str(getattr(e, "reason", "")) or str(e) or e.__class__.__name__)[:250]
