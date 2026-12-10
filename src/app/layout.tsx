import type { Metadata } from "next";
import "leaflet/dist/leaflet.css";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "The Lost & Found Detective | Autonomous Campus AI Investigation",
  description:
    "AI-powered multi-agent lost & found investigation platform with visual similarity, contextual matching, and secure ownership verification.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-lg focus:bg-blue-600 focus:text-white focus:text-sm focus:font-medium"
        >
          Skip to main content
        </a>
        <AuthProvider>
          <Navbar />
          <main tabIndex={-1} id="main-content" className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-8">
            {children}
          </main>
          <footer className="border-t border-slate-200 bg-white py-5 text-center text-xs text-slate-600">
            The Lost &amp; Found Detective • Multi-Agent Campus Investigation Platform
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
