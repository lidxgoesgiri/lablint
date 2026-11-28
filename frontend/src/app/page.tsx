import { ApiStatus } from "@/components/layout/api-status";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-3 p-8">
      <h1 className="text-3xl font-semibold tracking-tight">LabLint</h1>
      <p className="text-muted-foreground">Every number in your lab report, recomputed.</p>
      <ApiStatus />
    </main>
  );
}
