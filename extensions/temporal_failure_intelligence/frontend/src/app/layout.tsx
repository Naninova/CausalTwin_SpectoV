import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CausalTwin 2.0 — JARVIS & Temporal Intelligence",
  description: "Isolated Temporal Failure Branch Intelligence & JARVIS Workspace",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
