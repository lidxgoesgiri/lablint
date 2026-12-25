<div align="center">

<img src=".github/assets/lablint-mark.svg" alt="LabLint logo" width="72" height="72" />

# LabLint

**Check the numbers before you hand it in.**

One slip in a lab report can change its conclusion, and checking the calculations by hand is slow work.<br />
LabLint recomputes what it can from the report's own data, shows each step, and names the likely mistake.

[![Live demo](https://img.shields.io/badge/Live%20demo-lablint.vercel.app-E8DCC7?style=flat-square&labelColor=0C0B0A)](https://lablint.vercel.app)
[![Watch the video](https://img.shields.io/badge/Video-2%3A26-FF7E76?style=flat-square&logo=youtube&logoColor=white&labelColor=0C0B0A)](https://youtu.be/t6mBr8FK6u8)
[![Built for SLAY HACKS 2026](https://img.shields.io/badge/Built%20for-SLAY%20HACKS%202026-262320?style=flat-square&labelColor=0C0B0A)](https://slayy-hacks.devpost.com/)
[![Backend CI](https://github.com/lidxgoesgiri/lablint/actions/workflows/backend.yml/badge.svg)](https://github.com/lidxgoesgiri/lablint/actions/workflows/backend.yml)
[![Frontend CI](https://github.com/lidxgoesgiri/lablint/actions/workflows/frontend.yml/badge.svg)](https://github.com/lidxgoesgiri/lablint/actions/workflows/frontend.yml)

**Try it:** [check a report](https://lablint.vercel.app/check) (no account, sample reports included) · [open a finished check](https://lablint.vercel.app/runs/example-pendulum) · [see the class dashboard](https://lablint.vercel.app/batches/demo)

<a href="https://youtu.be/t6mBr8FK6u8"><img src=".github/assets/video-thumbnail.jpg" alt="Watch the demo video on YouTube. One lab report says 12.13 m, its data say 14.7 m." width="640" /></a>

</div>

## What it does

A lab report holds dozens of calculations. The report in the video calculates that a steel ball flies **12.13 m**. Its own launch speed and angle give **14.7 m**. LabLint shows both numbers and the steps from the data to the second one, and it names the likely mistake: the calculator was set to radians.

An AI model reads the report, and ordinary code does the arithmetic. The same confirmed reading gives the same answer each time.

![LabLint home page with an example you can click through: a pendulum report with three issues, and flag B-01 with the reported 9.35 ± 0.03 m/s², the expected 9.35 ± 0.05 m/s² and the likely mistake "Power factor dropped"](.github/assets/screenshots/01-landing-hero.png)

## How it works

```mermaid
%%{init: {"flowchart": {"rankSpacing": 32, "nodeSpacing": 28}}}%%
flowchart TD
  A["Word or PDF report, raw data optional"] --> B["AI model reads the data, formulas, results and conclusion"]
  B --> C["Code drops a number that is not where the model says it is"]
  C --> D{"Is a number in doubt?"}
  D -- "yes" --> E["AI model calculates it again without seeing it"]
  D -- "no" --> F["You confirm or correct the reading"]
  E --> F
  F --> G["Code recomputes the results"]
  G --> H["Different: a flag with the steps"]
  G --> I["Same: a green tick"]
  G --> J["Cannot tell: listed as not checked"]
  classDef model fill:#84C3EF,stroke:#84C3EF,color:#0C0B0A
  classDef person fill:#E8DCC7,stroke:#E8DCC7,color:#0C0B0A
  class B,E model
  class F person
```

1. **Add a report.** Upload a Word file or a PDF with a text layer, in English or Indonesian. If the raw data is in a separate file, add it as XLSX or CSV. Then choose the lab: simple pendulum, Ohm's law, density, or the general physics lab for any other experiment. The sample buttons load a pendulum report with three planted mistakes, the projectile report from the video, or an Ohm's law report without mistakes.

   ![Upload page with demo-pendulum.docx attached, the three sample buttons, the four labs with Simple pendulum selected, and qwen4-35b-a3b as the recommended AI model](.github/assets/screenshots/02-upload-form.png)

2. **Confirm what was read.** Select a formula or a result to see its place in the report. You can correct it, delete it, or add one that is missing. If the model does not answer, or its daily budget is used up, you can enter the items yourself.

   ![Confirm page: the report on the left with the line "Result: g = 9.35 ± 0.03 m/s²" outlined, the formulas and claims that were read on the right, and the button "Looks right, check the numbers"](.github/assets/screenshots/03-claim-review.png)

   A model can pick a wrong formula and blame a right number, so LabLint tests its doubts before you see this page. When no known mistake explains a difference, or when the formula in the report looks wrong, it hides the number and has the model write the calculation again. If the new calculation gives the number in the report, LabLint drops the flag. It reports a wrong formula only when both answers give the same other number. If the second question gets no answer, the first result stays.

3. **See what is different.** A flag shows the number in the report, the number the data give, the likely mistake, and the steps between them. A green tick marks a result that came out the same. Below the flags, "N other results match" lists the numbers in the report next to the recomputed ones. "N results not checked" lists what LabLint found but had no safe way to recompute.

   ![Results page with flag B-01 open: reported 9.35 ± 0.03 m/s², expected 9.35 ± 0.05 m/s², likely mistake M-01 "Power factor dropped", and the seven steps of the calculation. Green ticks mark the matching results in the report on the left](.github/assets/screenshots/04-results-trace.png)

   Flags on a line fit or on agreement with a reference value include a chart. **Copy feedback**, **Download .md** and **Print / PDF** put the result into a comment box or on paper, steps included.

   ![Flag G-01 open: a chart puts the reported g (z = 15.3) and the recomputed g (z = 9.71) far from the reference value 9.81 m/s², although the report says that they agree. The export buttons are above the flags](.github/assets/screenshots/04b-agreement-chart.png)

4. **Read a clean result with care.** When nothing is flagged, the page says "No mistakes found" and how many results it recomputed. When more than one result in five could not be checked, it says that this is not an all-clear.

   ![Results page of an Ohm's law report: "No mistakes found", "All 3 results LabLint recomputed match the report", and a table with the slope, intercept and r² of the report next to the recomputed numbers](.github/assets/screenshots/05-all-clear.png)

5. **Look at a class.** The class dashboard is an example for teachers: 20 synthetic pendulum reports, checked ahead of time without the AI model. It shows which mistakes the class shares. You can open each report and export the feedback as CSV, but you cannot upload a class of your own yet.

   ![Class dashboard for 20 synthetic pendulum reports with 41 flags, the share of reports for each check and each likely mistake, and the button "Export CSV"](.github/assets/screenshots/06-class-dashboard.png)

## Blind tests

I ran 78 new synthetic reports through LabLint and through the AI model it uses, `qwen4-35b-a3b`, on its own. The reports come from physics, chemistry, biology, geology, soil science, engineering and food labs. They were written without access to the code. There are 78 planted mistakes in 51 of them, and the other 27 have none. Each set went through three rounds before anyone looked at a result.

**LabLint found about as many mistakes as the model alone, and called far fewer right numbers wrong.** The model alone got one request per report. LabLint sends three or four.

| Set | Reports | Mistakes found: LabLint | Mistakes found: model alone | Right numbers called wrong: LabLint | Right numbers called wrong: model alone |
|---|---|---|---|---|---|
| 1 (22 December 2026) | 12 | 9, 8, 8 of 12 | 7, 7, 5 of 12 | 0, 6, 1 | 24, 17, 14 |
| 2 (22 December 2026) | 12 | 8, 9, 8 of 12 | 9, 10, 7 of 12 | 7, 9, 7 | 8, 18, 19 |
| 3 (23 December 2026) | 12 | 4, 4, 5 of 12 | 7, 9, 8 of 12 | 0, 0, 0 | 3, 10, 4 |
| 4 (24 December 2026) | 14 | 11, 10, 10 of 14 | 11, 10, 10 of 14 | 5, 1, 0 | 13, 4, 15 |
| 5 (24 December 2026) | 14 | 8, 8, 7 of 14 | 8, 7, 8 of 14 | 3, 3, 2 | 16, 14, 5 |
| 6 (24 December 2026) | 14 | 10, 6, 9 of 14 | 5, 6, 7 of 14 | 1, 0, 1 | 4, 18, 10 |
| **All six** | **78** | **142 of 234** | **141 of 234** | **46** | **216** |

The three numbers in a cell are the three rounds. Set 3 went badly for LabLint because it recomputed what the student had written, so a wrong formula with neat arithmetic passed. It now asks the model about the formulas as well. A set is blind only once: I used the misses of each one to improve the next version.

The scoring is my own. Its rules, the reports, the answer keys and the raw answers are in [`samples/blind/`](samples/blind/).

<details>
<summary>Regression suite for the built-in labs: 48 of 48 expected flags</summary>

Measured on 24 December 2026 with 24 generated pendulum, Ohm's law and density reports that contain planted mistakes. Nobody corrected the reading.

| | DOCX | PDF |
|---|---|---|
| Expected flags that were raised | 48 of 48 | 48 of 48 |
| Raised flags that were right | 48 of 48 | 48 of 48 |
| Named mistakes that were right | 22 of 22 | 22 of 22 |
| Claims read as in the answer key (F1) | 93% | 93% |

The 48 flags come from A-01 (11), B-01 (7), F-01 (7), A-02 (4), G-01, G-02, G-03 and G-04 (3 each), E-01, E-02 and H-02 (2 each), and D-01 (1).

The same generator wrote the reports I used during development. The suite shows that the checks work for these three labs and says nothing about other reports.

</details>

## Limits

- **It misses mistakes, and it can flag a right number.** Read the steps before you change your report, and do not take a clean result as a guarantee.
- **It takes your readings as given.** It cannot judge how you measured.
- **It has no results on real student reports yet.** The blind sets also hold Word files only.
- **It reads text only.** It refuses scanned PDFs, so handwriting does not work, and it ignores pictures and charts. On a PDF page with two narrow columns it can lose a result.
- **It checks one report at a time.** The limits are 30 pages for a PDF, five data files, 10 MB per file and 25 MB in total.
- **It runs on free hosting.** The server can restart at any time, which takes about a minute.
- **Its pages and explanations are in English.**

## What it checks

| Code | What LabLint compares or looks for | Level |
|---|---|---|
| `A-01` | Mean, sample standard deviation, standard error and count `n` of the raw data | Error, Warning or Info |
| `A-02` | A calculated result against its formula and inputs | Error, Warning or Info |
| `B-01` | A propagated uncertainty, combined in quadrature by default | Error or Info |
| `B-02` | A calculated result without an uncertainty, although its inputs have one | Warning |
| `D-01` | A unit that does not fit the formula or the data column | Error |
| `D-02` | A result calculated without converting a unit prefix, such as cm used as m | Error |
| `E-01` | Significant figures of an uncertainty: one, or two when the first digit is 1. The general lab accepts one or two | Warning |
| `E-02` | A value that is not rounded to the same decimal place as its uncertainty | Warning |
| `F-01` | Slope and intercept of a linear fit, their uncertainties, and `r²` | Error or Warning |
| `G-01` | A conclusion that claims agreement with a reference value when the `z` score says otherwise | Error |
| `G-02` | A conclusion that claims disagreement when the two values are compatible | Info |
| `G-03` | A conclusion that rests on percent error alone, although the report has uncertainties | Warning |
| `G-04` | A percent error against the reference value | Error or Warning |
| `H-01` | Readings with more digits than the instrument can show (simple pendulum lab only) | Warning |
| `H-02` | Identical rows in a data table | Info |
| `H-03` | A mean that whole-number readings cannot give for this `n` (GRIM test) | Warning |

A wrong number is an Error. It is a Warning when the difference is a power of ten and the units behind it are unclear, or when one formula contradicts a whole table column. It is Info when the number is right in another way: rounding along the way, another rule for combining uncertainties, or a mean that leaves out one reading.

<details>
<summary>The 12 mistakes it can name</summary>

LabLint tries each of these mistakes on the data and keeps the ones that give the student's number. One match is called `likely`, several are called `possible`.

| Code | Mistake |
|---|---|
| `M-01` | A power left out when the uncertainty was propagated |
| `M-02` | Absolute uncertainties added for a product or a quotient |
| `M-03` | Standard deviation and standard error swapped |
| `M-04` | Population (`n`) and sample (`n - 1`) standard deviation swapped |
| `M-05` | Wrong unit prefix, off by a power of ten |
| `M-06` | Rounding in an intermediate step |
| `M-07` | Relative uncertainty written as an absolute one |
| `M-08` | Percent and fraction swapped |
| `M-09` | Another rule for combining uncertainties, such as a linear sum |
| `M-10` | Half of the range used as the uncertainty |
| `M-11` | Degrees and radians swapped |
| `M-12` | `x` and `y` swapped in a linear fit |

</details>

## Run it yourself

You need Git, Docker and GNU make.

```sh
git clone https://github.com/lidxgoesgiri/lablint.git
cd lablint
cp infra/.env.example infra/.env
make dev
```

This starts the web app on `http://localhost:3000`, the API on `http://localhost:8000`, and Postgres. To have a model read the reports, set `LLM_API_KEY` and `LLM_MODELS` in `infra/.env` first. The default provider is OpenRouter. `LLM_BASE_URL` takes the address of another OpenAI-compatible one.

For the commands below you also need [uv](https://docs.astral.sh/uv/), Node.js 24 and pnpm. Run `uv sync` in `backend/` and `pnpm install` in `frontend/` once.

| Command | What it does |
|---|---|
| `make test` | Runs the backend tests (pytest) and the frontend unit tests (Vitest). Tests that use the database need `TEST_DATABASE_URL` |
| `make lint` | Runs Ruff, mypy and import-linter on the backend, ESLint and the TypeScript compiler on the frontend |
| `make bench` | Has your model read the generated reports and scores the result. Set its key and name in `backend/.env` |
| `make api-types` | Updates the typed API client from the running backend |
| `pnpm test:e2e` | Runs the browser tests in `frontend/`, after `pnpm exec playwright install chromium` |

The environment variables are in three templates: [`infra/.env.example`](infra/.env.example) for Docker, and [`backend/.env.example`](backend/.env.example) and [`frontend/.env.example`](frontend/.env.example) for running a part on its own.

<details>
<summary>Deploy it on free plans</summary>

1. **Neon.** Create a Postgres project in AWS Singapore (`ap-southeast-1`) and copy its direct connection string.
2. **Render.** Create a Blueprint from [`render.yaml`](render.yaml) and fill in the values it asks for. Comments in the file explain them. The container runs the database migrations before it starts the API.
3. **Vercel.** Import the repository with `frontend` as root directory. Set `API_ORIGIN` for the `/api/*` rewrites and `NEXT_PUBLIC_API_ORIGIN` for uploads that go from the browser to the API.
4. **Shared secret.** Give `ORIGIN_SECRET` the same random value on Render and on Vercel (`openssl rand -hex 32`), then redeploy both. The API then counts its rate limits per visitor for requests that come through Vercel.
5. **CORS.** Set `FRONTEND_ORIGIN` in `render.yaml` to your Vercel URL. Browsers may upload files from that origin only.
6. **Staying awake.** Render puts a free service to sleep after 15 idle minutes, so the API calls its own `/api/v1/health` every 5 minutes. Set `KEEP_AWAKE_INTERVAL_S` to `0` to let it sleep. A month awake takes up to 744 of the 750 free hours of a workspace, so suspend other free services there.
7. **Health checks.** On Render the API asks its first model to read one line every 3 hours, about 8 requests a day. `/api/v1/ready` answers 503 while the database or that model does not answer. [`live.yml`](.github/workflows/live.yml) asks for it every 3 hours, and GitHub sends an email when that fails. Put your own address in the file.

Open `/api/v1/health` and `/api/v1/ready` on both URLs to verify the deployment.

</details>

## Architecture

| Part | Built with | Runs on |
|---|---|---|
| Web app, [`frontend/`](frontend/) | Next.js 16.4, React 19.3, Tailwind CSS 4.3, TanStack Query 5, GSAP 3, Motion 14 | Vercel |
| API and jobs, [`backend/`](backend/) | Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2 | Render |
| Check engine, [`backend/src/lablint/engine/`](backend/src/lablint/engine/) | SymPy, SciPy, NumPy, Pint, Lark | In the API |
| File readers, [`backend/src/lablint/ingestion/`](backend/src/lablint/ingestion/) | python-docx, pdfplumber, openpyxl, defusedxml | In the API |
| Database | Postgres | Neon |
| AI model | `qwen4-35b-a3b`, with `deepseek-v4.1-flash-1017` and `glm-5.3-flash` as other choices | Adaption, with OpenRouter as an option |

The engine and the explanations it shows are plain Python and text templates. They have no access to the network, the database or the model, and import-linter enforces that in CI. Versions and all other dependencies are in [`backend/pyproject.toml`](backend/pyproject.toml) and [`frontend/package.json`](frontend/package.json).

## Privacy

- **Take out names, student IDs and signatures before you upload.** The text of a report goes to the AI provider, which may store it or use it for training. You have to confirm that your file has no personal data.
- **Anyone with the link can open a check.** The link contains a random 128-bit ID.
- **The server deletes uploaded files within 24 hours.** It deletes the text, claims and flags of a check after 90 days, or at once with `DELETE /api/v1/runs/{id}`. The site has no button for that yet. The stored reading of a report goes 90 days after its last use.
- **It refuses risky files before it reads them:** password-protected files, macros, zip bombs, and XML with a DTD or entities.
- **One address can start 20 checks and upload 60 files per hour.**

## Tests

The backend and the frontend each have a workflow in [`.github/workflows/`](.github/workflows/). It runs only when that part of the repository changes, and it calls no model.

- **Backend:** Ruff, mypy in strict mode, import-linter, and pytest with Postgres 16.
- **Frontend:** ESLint, the TypeScript compiler, Vitest, a production build, and Playwright tests against a typed fake API.
- **Golden suite, part of pytest:** the engine must raise exactly the expected flags on 65 generated reports, on two showcase reports, and on six reports of other experiments and layouts ([`samples/varied/`](samples/varied/)). In 15 course reports from other labs ([`samples/other_labs/`](samples/other_labs/)), each with three stored readings by the model, it must find every planted mistake and accuse no other number.
- **Uncertainties:** the propagation is compared with a Monte Carlo simulation (JCGM 101:2008).

## Credits

Built by Ida Bagus Giri Krisnabhawa for [SLAY HACKS 2026](https://slayy-hacks.devpost.com/).
