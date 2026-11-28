"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";

export function ApiStatus() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/v1/health");
      if (error || !data) throw new Error("Health check failed");
      return data;
    },
  });

  const label = health.isPending ? "checking…" : health.isError ? "unreachable" : health.data.status;
  return (
    <p role="status" className="font-mono text-sm">
      API: {label}
    </p>
  );
}
