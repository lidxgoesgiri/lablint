import type { Metadata } from "next";
import Link from "next/link";
import { LogoMark } from "@/components/layout/logo-mark";
import { buttonVariants } from "@/components/ui/button";

export const metadata: Metadata = { title: "Page not found · LabLint" };

/** Every address the app does not know. Next's own page for this is white, on a dark site. */
export default function NotFound() {
  return (
    <main id="main" className="mx-auto flex w-full max-w-2xl flex-1 flex-col items-start justify-center px-4 py-24 sm:px-6">
      <Link href="/" translate="no" className="inline-flex h-9 items-center gap-2 font-heading text-lg font-semibold tracking-tight">
        <LogoMark className="size-6 shrink-0" />
        LabLint
      </Link>
      <p className="tabular mt-12 text-sm text-muted-foreground">404</p>
      <h1 className="mt-2 text-4xl sm:text-5xl">Page not found</h1>
      <p className="type-lead mt-4 text-muted-foreground">
        There is nothing at this address. Check the link, or start from one of the pages below.
      </p>
      <div className="mt-10 flex flex-wrap gap-3">
        <Link href="/check" className={buttonVariants({ size: "lg" })}>
          Check a report
        </Link>
        <Link href="/" className={buttonVariants({ variant: "outline", size: "lg" })}>
          Back to the start
        </Link>
      </div>
    </main>
  );
}
