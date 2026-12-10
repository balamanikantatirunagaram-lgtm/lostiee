import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "The Lost & Found Detective",
  description: "Match lost and found belongings on campus, verify ownership privately, and arrange a staffed handover.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-blue-700 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
        >
          Skip to main content
        </a>
        {children}
        <footer className="mt-auto border-t border-slate-200 bg-white px-4 py-5 text-center text-sm text-slate-600">
          The Lost &amp; Found Detective
        </footer>
      </body>
    </html>
  );
}
