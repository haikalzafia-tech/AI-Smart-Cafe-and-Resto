import type { Metadata } from "next";
import WajibScan from "./components/WajibScan";
import "./globals.css";

export const metadata: Metadata = {
  title: "Treehouse Cafe and Resto",
  description:
    "Lihat menu, pesan dari meja, dan beri ulasan di Treehouse Cafe and Resto.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="id"
      className="h-full antialiased"
    >
      <body className="flex min-h-full flex-col bg-krem font-sans text-teks"><WajibScan>{children}</WajibScan></body>
    </html>
  );
}