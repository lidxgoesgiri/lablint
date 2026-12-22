import Link from "next/link";
import { LogoMark } from "@/components/layout/logo-mark";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { buttonVariants } from "@/components/ui/button";
import { DemoBanner } from "@/features/run-status/demo-banner";
import { WakeServer } from "@/features/run-status/wake-server";
import { cn } from "@/lib/utils";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 w-full max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link href="/" translate="no" className="inline-flex h-9 items-center gap-2 font-heading text-lg font-semibold tracking-tight">
            <LogoMark className="size-6 shrink-0" />
            LabLint
          </Link>
          <nav aria-label="App" className="flex items-center gap-1">
            {/* On a phone both links only fit beside the logo when this one reads "Dashboard", and
                below 380px (the theme menu sits there too) not even then: there the landing page is the way in. */}
            <Link
              href="/batches/demo"
              aria-label="Class dashboard"
              className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "max-sm:capitalize max-[379px]:hidden")}
            >
              <span>
                <span className="max-sm:hidden">Class </span>dashboard
              </span>
            </Link>
            <ThemeToggle />
            <Link href="/check" className={buttonVariants({ variant: "outline", size: "sm" })}>
              Check a report
            </Link>
          </nav>
        </div>
      </header>
      <WakeServer />
      <DemoBanner />
      <main id="main" className="flex-1">
        {children}
      </main>
    </>
  );
}
