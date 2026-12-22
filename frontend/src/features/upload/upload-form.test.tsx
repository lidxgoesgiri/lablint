import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, describe, expect, it, vi } from "vitest";
import { UploadForm } from "./upload-form";

// The form talks to the API here, so the test sees exactly what a submission sends.
vi.hoisted(() => vi.stubEnv("NEXT_PUBLIC_API_MOCK", "false"));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
afterAll(() => vi.unstubAllEnvs());

const MODELS = [
  { id: "deepseek-v4-flash", name: "deepseek-v4-flash", recommended: true },
  { id: "baidu/ernie-5.5-flash-preview:free", name: "ernie-5.5-flash-preview", recommended: false },
];

const LABS = [{ id: "pendulum", title: "Simple pendulum" }];
const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));

type Answer = () => Promise<Response>;

/** Renders the form with the API answering as the backend does. Returns the submissions it received. */
function form({
  models = MODELS,
  labs = () => json(LABS),
  sample = () => Promise.resolve(new Response("docx")),
}: { models?: typeof MODELS; labs?: Answer; sample?: Answer } = {}) {
  const submissions: Record<string, unknown>[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (url === "/api/v1/labs") return labs();
      if (url.startsWith("/samples/")) return sample();
      if (url === "/api/v1/models") return json(models);
      if (url === "/api/v1/uploads") return json({ id: "upload-1", upload_url: "/api/v1/uploads/upload-1?token=t" }, 201);
      if (url === "/api/v1/submissions") {
        submissions.push(JSON.parse(String(init?.body)) as Record<string, unknown>);
        return json({ submission_id: "submission-1", run_id: "run-1" }, 202);
      }
      throw new Error(`unexpected request to ${url}`);
    }),
  );
  vi.stubGlobal(
    "XMLHttpRequest",
    class {
      status = 200;
      upload = {};
      onload: () => void = () => {};
      open() {}
      setRequestHeader() {}
      send() {
        this.onload();
      }
    },
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <UploadForm />
    </QueryClientProvider>,
  );
  return submissions;
}

async function fillInAndSubmit() {
  const report = new File(["report"], "report.docx", {
    type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  });
  fireEvent.change(screen.getByLabelText("Lab report"), { target: { files: [report] } });
  fireEvent.click(await screen.findByRole("radio", { name: "Simple pendulum" }));
  fireEvent.click(screen.getByLabelText("I understand, and my upload contains no personal data."));
  fireEvent.click(screen.getByRole("button", { name: "Check my report" }));
}

const radio = (name: string | RegExp) => screen.findByRole("radio", { name }) as Promise<HTMLInputElement>;

describe("UploadForm model choice", () => {
  it("offers the models by name, with the recommended one already picked", async () => {
    form();
    expect((await radio(/^deepseek-v4-flash.*Recommended$/)).checked).toBe(true);
    expect((await radio("ernie-5.5-flash-preview")).checked).toBe(false);
  });

  it("sends the model the visitor picked with the submission", async () => {
    const submissions = form();
    fireEvent.click(await radio("ernie-5.5-flash-preview"));
    await fillInAndSubmit();
    await waitFor(() => expect(submissions).toHaveLength(1));
    expect(submissions[0].model).toBe("baidu/ernie-5.5-flash-preview:free");
  });

  // A named model runs alone at the API. Unnamed, the API starts with the recommended one and
  // goes on to its next model when that one cannot answer.
  it("names no model when the visitor leaves the choice alone", async () => {
    const submissions = form();
    expect((await radio(/Recommended$/)).checked).toBe(true);
    await fillInAndSubmit();
    await waitFor(() => expect(submissions).toHaveLength(1));
    expect(submissions[0]).not.toHaveProperty("model");
  });

  it("sends the recommended model once the visitor has picked it", async () => {
    const submissions = form();
    fireEvent.click(await radio("ernie-5.5-flash-preview"));
    fireEvent.click(await radio(/Recommended$/));
    await fillInAndSubmit();
    await waitFor(() => expect(submissions).toHaveLength(1));
    expect(submissions[0].model).toBe("deepseek-v4-flash");
  });

  it("shows no choice and names no model when none is offered", async () => {
    const submissions = form({ models: [] });
    await fillInAndSubmit();
    await waitFor(() => expect(submissions).toHaveLength(1));
    expect(submissions[0]).not.toHaveProperty("model");
    expect(screen.queryByRole("radiogroup", { name: "AI model" })).toBeNull();
  });
});

describe("UploadForm after an upload went through", () => {
  it("is empty and ready for the next report", async () => {
    const submissions = form();
    await fillInAndSubmit();
    await waitFor(() => expect(submissions).toHaveLength(1));

    // The route stays mounted, hidden, behind the run page: this is the form the visitor comes back to.
    const submit = screen.getByRole<HTMLButtonElement>("button", { name: /Check my report|Uploading/ });
    await waitFor(() => expect(submit.disabled).toBe(false));
    await waitFor(() => expect(screen.queryByText("report.docx")).toBeNull());
    expect(screen.queryByRole("progressbar")).toBeNull();
    // Consent is given per upload (FR-UP-6). The lab is the same for a whole class, so it stays.
    expect(screen.getByLabelText<HTMLInputElement>("I understand, and my upload contains no personal data.").checked).toBe(false);
    expect((await radio("Simple pendulum")).checked).toBe(true);
  });
});

describe("UploadForm on a server that was asleep", () => {
  it("says the server is waking up once the labs have kept the visitor waiting", async () => {
    vi.useFakeTimers();
    let wake: (response: Response) => void = () => {};
    form({ labs: () => new Promise<Response>((resolve) => (wake = resolve)) });

    // A normal answer takes well under this: no notice for it.
    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(screen.queryByText(/waking up/)).toBeNull();
    await act(() => vi.advanceTimersByTimeAsync(1500));
    expect(screen.getByRole("status").textContent).toContain("The server is waking up");

    wake(new Response(JSON.stringify(LABS)));
    await act(() => vi.advanceTimersByTimeAsync(100));
    expect(screen.queryByText(/waking up/)).toBeNull();
    expect(screen.getByRole("radio", { name: "Simple pendulum" })).toBeTruthy();
  });

  it("does not ask again, nor speak of waking up, when the host refuses to wake it", async () => {
    vi.useFakeTimers();
    const labs = vi.fn(() => Promise.resolve(new Response("<title>Just a moment...</title>", { status: 429 })));
    form({ labs });

    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(labs).toHaveBeenCalledOnce();
    expect(screen.getByText("The labs load once the server is awake.")).toBeTruthy();
    expect(screen.queryByText(/waking up|could not be loaded/)).toBeNull();
  });

  it("still tries a few times when the server fails for another reason", async () => {
    vi.useFakeTimers();
    const labs = vi.fn(() => json({ type: "about:blank", title: "Bad Gateway", status: 502 }, 502));
    form({ labs });

    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(labs).toHaveBeenCalledTimes(4);
    expect(screen.getByText("Labs could not be loaded. Reload the page to try again.")).toBeTruthy();
  });
});

describe("UploadForm sample report", () => {
  const useSample = (name = "Pendulum") => fireEvent.click(screen.getByRole("button", { name }));
  const ALL_LABS = [
    { id: "pendulum", title: "Simple pendulum" },
    { id: "ohms_law", title: "Ohm's law" },
    { id: "density", title: "Density" },
    { id: "general", title: "General physics lab" },
  ];

  it.each([
    ["Pendulum", "demo-pendulum.docx", "Simple pendulum"],
    ["Projectile · General lab", "demo-projectile.docx", "General physics lab"],
    ["Ohm's law · Clean", "demo-ohms-clean.docx", "Ohm's law"],
  ])("fills in the %s sample and the lab it is for with one click", async (button, file, lab) => {
    form({ labs: () => json(ALL_LABS) });
    await radio(lab);
    useSample(button);
    expect(await screen.findByText(file)).toBeTruthy();
    expect((await radio(lab)).checked).toBe(true);
  });

  it("sends the sample like a report the visitor chose, once the visitor has ticked the consent", async () => {
    const submissions = form();
    useSample();
    await screen.findByText("demo-pendulum.docx");
    fireEvent.click(screen.getByRole("button", { name: "Check my report" }));
    // Taking the sample is not consent: nothing is sent yet.
    expect(submissions).toHaveLength(0);
    fireEvent.click(screen.getByLabelText("I understand, and my upload contains no personal data."));
    fireEvent.click(screen.getByRole("button", { name: "Check my report" }));
    await waitFor(() => expect(submissions).toHaveLength(1));
    expect(submissions[0]).toMatchObject({ upload_ids: ["upload-1"], lab: "pendulum", privacy_consent: true });
  });

  it("says so when the sample cannot be fetched", async () => {
    form({ sample: () => Promise.resolve(new Response("", { status: 404 })) });
    useSample();
    expect((await screen.findByRole("alert")).textContent).toBe("The sample report could not be loaded.");
  });
});
