# UI Prototype

A browser prototype that shows CGEE in context. It draws an Attractor-style coding pipeline, the software factory, as a left-to-right node graph built with [React Flow](https://reactflow.dev/). At each decision point, a language model reads the pipeline's state and picks the next step. When a check fails, its fix step loops back to re-run the step the check reads, such as Add Tests back to Test, and the model is asked again on the new state; a run that reaches the same decision a fourth time goes to human review. The prototype runs that pipeline once, or ten times from the same state, and shows where the runs go.

The CGEE confidence gate sits behind a feature flag and is off by default, so the factory is first seen running without it. With the flag on, every decision is marked as gated by a CGEE badge, drawn with React Flow's node toolbar, and gains a link to human review; no other steps are added. The gate re-asks the model when its answer is less than 99.75% sure, and sends the decision to human review if the re-asks disagree.

The app opens in dark mode. The Appearance setting on the Console page switches to light mode, and the choice is kept between visits.

All answers come from sample data in `data/sample/hexfall.json` at the repository root. They are illustrative, not study results. `src/sampleData.ts` loads the file and checks every field as it does, so a mistake in the file stops the app with a message naming the field. Editing the file while `npm run dev` is running updates the app at once.

## Running It

Requires Node.js 20 or later. From this folder:

1. `npm install`: install the dependencies.
2. `npm run dev`: serve the app at http://localhost:5173, reloading on every change. The Worker behind `/api/*` runs too, reading the local data store described under [Data API](#data-api).
3. `npm run build`: type-check the app and the Worker, and build them into `dist/client/` and `dist/cgee/`.
4. `npm run lint`: lint the source with oxlint.
5. `npm run cf-typegen`: regenerate `worker-configuration.d.ts`, the Worker's types, after a change to `wrangler.jsonc`.

## Deploying

The app is hosted on Cloudflare Workers as static assets, with a Worker in front of `/api/*`, configured in `wrangler.jsonc`. Any other path that is not a file is served the app's `index.html`, so a direct link such as `/factories/hexfall` opens that page. From this folder, signed in with `npx wrangler login`:

1. `CLOUDFLARE_ACCOUNT_ID=<account id> npm run deploy`: build the app and upload it. The account is passed this way rather than kept in the configuration.

Deploying, creating the remote data namespace and loading remote data are done only on explicit request, never as part of another step.

## Data API

The Worker in `worker/index.ts` serves stored data from a Cloudflare KV (key-value) namespace bound as `DATA`. Each key is a repository file path, and each value is a JSON object describing that file.

| Request | Response |
| --- | --- |
| `GET /api/data/<path>` | The JSON value stored under `<path>`, such as `/api/data/data/sample/hexfall.json` |
| `GET /api/data/<path>` with no such key | `404` with `{"error": "..."}` |
| `GET /api/data/<path>` with a malformed `%` escape | `400` with `{"error": "..."}` |
| Any other method on `/api/data/<path>` | `405` with `{"error": "..."}` and an `Allow: GET` header |

Cloudflare runs the Worker only for `/api/*` (`run_worker_first` in `wrangler.jsonc`). Every other request goes straight to the static assets.

Data is loaded from a bulk file: a JSON array of `{"key": "<path>", "value": "<JSON text>"}` entries, where `value` is the stored object written as a string. From this folder:

1. `npm run kv:local -- <bulk file>`: load the file into the local store under `.wrangler/state/`, which `npm run dev` reads. Restarting the dev server is not needed.
2. `npm run kv:remote -- <bulk file>`: load the file into the deployed namespace. This writes to the Cloudflare account, so it is run only on explicit request.

The namespace `id` in `wrangler.jsonc` is a placeholder. The local store works with it as it is. Before the first remote load, a real namespace is created with `npx wrangler kv namespace create DATA` and its `id` replaces the placeholder; like a remote load, this happens only on explicit request.

## Pages

A navigation menu on the left leads to each page. Its menu button collapses it to a rail of icons, and the choice is kept between visits.

| Path | Page |
| --- | --- |
| `/factories/hexfall` | The factory building Hexfall, listed by product name under Factories. `/` leads here. Each further product gets its own factory at `/factories/<product>`. |
| `/console` | The Console, holding settings for now: the colour scheme. |

## Feature Flags

Flags are defined with their defaults in `src/flags.ts`. Each flag can be set from the page address, and the app writes a changed flag back to it:

| Flag | Default | Effect |
| --- | --- | --- |
| `confidenceGate` | off | Puts the confidence gate in front of every decision. `?confidenceGate=on` opens the app with it on. |

## Source Layout

| File | Contents |
| --- | --- |
| `src/App.tsx` | The routes, and the feature flags shared across pages |
| `src/routes.ts` | The pages' addresses, shared by the routes and the menu |
| `src/AppShell.tsx` | The collapsible navigation menu beside the current page |
| `src/storedState.ts` | Choices kept in the browser between visits: the menu and the colour scheme |
| `src/SoftwareFactory.tsx` | The Software Factory page: header, run controls, flag switch and graph |
| `src/Console.tsx` | The Console page and its Appearance setting |
| `src/pipeline.ts` | The pipeline's steps and links, their layout, and the walk of one run through them |
| `src/gate.ts` | The confidence gate's rule for one run of one decision |
| `src/sampleData.ts` | Loads and checks the sample answers from `data/sample/hexfall.json` |
| `src/StepNode.tsx` | The graph node that draws each kind of step, and the CGEE badge on a gated decision |
| `src/RouteEdge.tsx` | The graph edge, coloured by route, with its label drawn by React Flow's edge label renderer and its run count in an edge toolbar callout |
| `src/theme.ts` | The colours of steps and routes, shared by nodes, edges and the minimap, and the dark or light scheme |
| `src/index.css` | The surface colours of the dark and light schemes |
| `src/icons.tsx` | The icons on the run controls and in the menu |
| `src/RunSummary.tsx` | The figures for what has just run, in a panel pinned to the graph's top-left corner |
| `src/KeyValueList.tsx` | The labelled-value list used by the run summary and the decision panel |
| `src/DecisionPanel.tsx` | The side panel showing one decision's input and answers |
| `src/flags.ts`, `src/FlagsProvider.tsx` | The feature flags |
| `worker/index.ts` | The Worker that answers `/api/data/<path>` from the data store and hands every other request to the static assets |
| `worker-configuration.d.ts` | The Worker's types, generated from `wrangler.jsonc` by `npm run cf-typegen` |
| `wrangler.jsonc` | The Cloudflare configuration: the Worker, the static assets and the `DATA` binding |
