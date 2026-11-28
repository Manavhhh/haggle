import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Haggle — Autonomous Seller Agent",
  description: "Deterministic negotiation engine with Apple-grade live control room",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
