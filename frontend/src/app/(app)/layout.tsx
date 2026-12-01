import Link from "next/link";
import { DemoBanner } from "@/features/run-status/demo-banner";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <header className="border-b border-border">
        <div className="mx-auto flex h-14 w-full max-w-7xl items-center justify-between px-4">
          <Link href="/" className="font-semibold tracking-tight">
            LabLint
          </Link>
          <nav aria-label="App">
            <Link href="/check" className="text-sm text-muted-foreground hover:text-foreground">
              Check a report
            </Link>
          </nav>
        </div>
      </header>
      <DemoBanner />
      <main id="main" className="flex-1">
        {children}
      </main>
    </>
  );
}
