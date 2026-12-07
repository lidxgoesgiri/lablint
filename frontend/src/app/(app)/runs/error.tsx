"use client";

import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";

/** A crash while a run page is drawn. Next's own page for this names neither the app nor a way on. */
export default function RunError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="mx-auto w-full max-w-7xl px-4 pt-8 pb-24 sm:px-6 sm:pt-10">
      <h1 className="text-3xl sm:text-4xl">This page could not be shown</h1>
      <p role="alert" className="mt-2 max-w-xl text-muted-foreground">
        Something went wrong while showing this run. Try again, or check another report.
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <Button size="lg" onClick={() => retry()}>
          Try again
        </Button>
        <Link href="/check" className={buttonVariants({ variant: "outline", size: "lg" })}>
          Check a report
        </Link>
      </div>
    </div>
  );
}
