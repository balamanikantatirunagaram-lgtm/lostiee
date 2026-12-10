import { Search } from "lucide-react";

export default function PublicLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 py-3 sm:px-6">
          <a href="/" className="inline-flex min-h-11 items-center gap-2.5 font-semibold tracking-tight text-slate-900">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-blue-800 text-white">
              <Search className="h-4 w-4" aria-hidden="true" />
            </span>
            Lost &amp; Found Detective
          </a>
          <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-3 text-sm font-medium sm:gap-5">
            <a href="/demo" className="inline-flex min-h-11 items-center px-2 text-blue-800 hover:underline">Explore demo</a>
            <a href="/login" className="inline-flex min-h-11 items-center px-2 text-slate-700 hover:underline">Sign in</a>
          </nav>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
        {children}
      </main>
    </>
  );
}
