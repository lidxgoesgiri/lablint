import { queryOptions } from "@tanstack/react-query";
import { runsApi } from "@/lib/api/runs";
import { isAsleep } from "@/lib/api/runs-http";

// Three more tries, as by default, unless the API is asleep: WakeServer takes over then.
const retry = (failures: number, error: Error) => failures < 3 && !isAsleep(error);

// Shared by the upload form and the landing page, which asks early to wake a sleeping API.
export const labsQuery = queryOptions({ queryKey: ["labs"], queryFn: () => runsApi.listLabs(), retry });
export const modelsQuery = queryOptions({ queryKey: ["models"], queryFn: () => runsApi.listModels(), retry });
