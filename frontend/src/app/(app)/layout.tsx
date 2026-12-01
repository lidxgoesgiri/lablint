import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { DemoBanner } from "@/features/run-status/demo-banner";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 w-full max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link href="/" translate="no" className="inline-flex h-9 items-center font-heading text-lg font-semibold tracking-tight">
            LabLint
          </Link>
          <nav aria-label="App">
            <Link href="/check" className={buttonVariants({ variant: "outline", size: "sm" })}>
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
