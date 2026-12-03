import { queryOptions } from "@tanstack/react-query";
import { runsApi } from "@/lib/api/runs";

// Shared by the upload form and the landing page, which asks early to wake a sleeping API.
export const labsQuery = queryOptions({ queryKey: ["labs"], queryFn: () => runsApi.listLabs() });
export const modelsQuery = queryOptions({ queryKey: ["models"], queryFn: () => runsApi.listModels() });
