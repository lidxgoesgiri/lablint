import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { ApiError } from "@/lib/api/runs-http";
import AppLayout from "./layout";

afterEach(cleanup);

const show = (page: React.ReactNode) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AppLayout params={Promise.resolve({})}>{page}</AppLayout>
    </QueryClientProvider>,
  );

it("leads from every app page to the upload form and to the class dashboard", () => {
  show("page");
  const nav = within(screen.getByRole("navigation", { name: "App" }));

  expect(nav.getByRole("link", { name: "Check a report" }).getAttribute("href")).toBe("/check");
  expect(nav.getByRole("link", { name: "Class dashboard" }).getAttribute("href")).toBe("/batches/demo");
});

it("has the theme menu on every app page", () => {
  show("page");
  const nav = within(screen.getByRole("navigation", { name: "App" }));
  expect(nav.getByRole("button", { name: "Color theme" }).getAttribute("aria-haspopup")).toBe("menu");
});

it("says so on every app page when the server is asleep", async () => {
  function Page() {
    const asleep = new ApiError({ type: "about:blank", title: "The server is asleep.", status: 429, code: "server_asleep" });
    useQuery({ queryKey: ["any"], queryFn: () => Promise.reject(asleep), retry: false });
    return null;
  }
  show(<Page />);
  expect(await screen.findByText("The server is waking up.")).toBeTruthy();
});
