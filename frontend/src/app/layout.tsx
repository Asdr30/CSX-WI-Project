import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Lead Triage Control Room",
  description: "Messy lead intake and triage dashboard",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
