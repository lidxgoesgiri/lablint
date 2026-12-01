import type { Metadata } from "next";
import { UploadForm } from "@/features/upload/upload-form";

export const metadata: Metadata = { title: "Check a report · LabLint" };

export default function CheckPage() {
  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-10">
      <h1 className="text-3xl font-semibold tracking-tight">Check a report</h1>
      <p className="mt-2 mb-8 text-muted-foreground">
        Upload your lab report. LabLint reads its structure, asks you to confirm what it read, then recomputes every
        number with a deterministic engine.
      </p>
      <UploadForm />
    </div>
  );
}
