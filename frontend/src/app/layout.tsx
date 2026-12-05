import type { Metadata } from "next";
import "./globals.css";
import { ToastProvider } from "@/hooks/useToast";
import { ActiveProjectProvider } from "@/hooks/useActiveProject";
import { AppShell } from "@/components/layout/AppShell";

export const metadata: Metadata = {
  title: "CausalTwin — AI Industrial Failure Investigation Platform",
  description: "From sensor anomalies to evidence-based failure investigation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-sans antialiased bg-obsidian text-slate-100">
        <ToastProvider>
          <ActiveProjectProvider>
            <AppShell>{children}</AppShell>
          </ActiveProjectProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
