import type { Metadata } from "next";
import { UploadForm } from "@/features/upload/upload-form";

export const metadata: Metadata = { title: "Check a report · LabLint" };

export default function CheckPage() {
  return (
    <div className="mx-auto w-full max-w-2xl px-4 pt-12 pb-24 sm:px-6 sm:pt-16">
      <h1 className="text-4xl sm:text-5xl">Check a report</h1>
      <p className="type-lead mt-4 mb-10 text-muted-foreground">
        LabLint reads the structure of your report, asks you to confirm what it read, then recomputes every number.
      </p>
      <UploadForm />
    </div>
  );
}
