# UI Prototype

A browser prototype that shows CGEE in context. Each factory is an Attractor-style coding pipeline, drawn as a left-to-right node graph with [React Flow](https://reactflow.dev/) and laid out by ELK. At each routing point a language model reads the pipeline's state and picks the next step. The prototype plays one recorded pass through the pipeline, or tallies every pass, and shows where they went.

There are two factories:

- Hexfall: a sample pipeline with two checks, whose fixes loop back to re-produce the evidence their check reads. Its records are illustrative.
- Shop Web: one check, the build-warnings decision, shown from the study's own policy-pilot records under the constant load.

The CGEE confidence gate sits behind a feature flag and is off by default, so a factory is first seen without it. Switching it on shows the records made with the gate: every routing point gets a CGEE badge, drawn with React Flow's node toolbar, and its own human-review step above it. A person there decides in the model's place, so the review step leads on to the routing point's yes and no targets. The records do not say which one the person chose, so a run sent to review is shown ending there. The policy each factory used, and its settings, are shown in the decision panel.

The app opens in dark mode. The Appearance setting on the Console page switches to light mode, and the choice is kept between visits.

## Factory Data

Every factory is data in the study's own formats, exported for the UI by `cgee.exporter`:

- Index: `data/factories/index.json` lists the factory manifests, in menu order.
- Policy catalogue: `data/factories/policies.json` describes each policy once for every factory, under the policy tag its records carry: its code, its description, which gate-config fields it shows as settings, and, for a policy that can send a decision to a person, `escalates_to`: the name of the review step it sends it to. When a factory's policy escalates, each routing point gets its own review step with that name.
- Manifest: `data/factories/<slug>/factory.json` names the product, the pipeline, the edge files, which edges each routing point is decided on (with a `yes_route` for an edge that has none), and for each policy its records files and, for a gated policy, the gate config its records were made with.
- Pipeline: a DOT file in the executor's conventions. The start is the `Mdiamond` node and the exit the `Msquare`. Human review is not part of the pipeline: it comes from the policy catalogue. A `hexagon` is a human gate inside the flow, laid out with the other steps and drawn in the human-review style. A routing point has two conditional links, and a node's `max_retries` limits how often a pass may reach it.
- Edges: corpus-edge files (`condition`, `snapshot`, and optionally `yes_route` and `snapshot_title`).
- Gate config: the study's gate config file, such as `configs/gate_config.json`. A gated policy's settings are read from it, and every record must name it by its `config_id`.
- Records: decision records in JSON Lines. Records sharing a `pipeline_run_id` are one pass, in `pipeline_step` order. A record without one is a pass of its own.

The exporter reads the DOT with the harvest parser, works out each routing point's routes with the executor's rules, validates every edge and record, and follows every pass. The UI only draws and plays what it exports; it holds no factory-specific code. Adding a factory takes a manifest, a DOT file and its records, and a line in the index.

## Running It

Requires Node.js 22.22 or later, the oldest version `react-router` supports. From this folder:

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
| `GET /api/data/<path>` | The JSON value stored under `<path>`, such as `/api/data/data/factories/index.json` |
| `GET /api/data/<path>` with no such key | `404` with `{"error": "..."}` |
| `GET /api/data/<path>` with a malformed `%` escape | `400` with `{"error": "..."}` |
| Any other method on `/api/data/<path>` | `405` with `{"error": "..."}` and an `Allow: GET` header |

Cloudflare runs the Worker only for `/api/*` (`run_worker_first` in `wrangler.jsonc`). Every other request goes straight to the static assets.

Each stored value is a repository file: `{"source": "<path>", "sha256": "<of the file>", "content": "<its text, unchanged>"}`. The index also carries the list of factories, and each manifest the factory's `view`: its graph, its edges and every recorded pass. The UI checks each value's SHA-256 on arrival. From this folder:

1. `npm run kv:export`: run the exporter from the repository root into `.wrangler/kv-bulk.json`.
2. `npm run kv:local`: export, then load the local store under `.wrangler/state/`, which `npm run dev` reads. Restarting the dev server is not needed.
3. `npm run kv:remote`: export, then load the deployed namespace. This writes to the Cloudflare account, so it is run only on explicit request.

The namespace `id` in `wrangler.jsonc` is a placeholder. The local store works with it as it is. Before the first remote load, a real namespace is created with `npx wrangler kv namespace create DATA` and its `id` replaces the placeholder; like a remote load, this happens only on explicit request.

## Pages

A navigation menu on the left leads to each page. Its menu button collapses it to a rail of icons, and the choice is kept between visits.

| Path | Page |
| --- | --- |
| `/factories/<slug>` | A factory from the exported index, listed by name under Factories. `/` leads to the first. |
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
| `src/SoftwareFactory.tsx` | A factory's page: header, run controls, flag switch, graph, and playback of the recorded passes |
| `src/factoryData.ts` | Loads the exported factories from `/api/data/`, checking each file's SHA-256 |
| `src/layout.ts` | Lays the graph out with ELK, routes its links, and places each routing point's review step and its exits |
| `src/Console.tsx` | The Console page and its Appearance setting |
| `src/pipeline.ts` | Step kinds, link routes, and the tally of recorded passes |
| `src/gate.ts` | How verdicts, routes and token probabilities are written on screen |
| `src/policies.ts` | A policy's code, tag, description and settings, from the policy catalogue and its gate config |
| `src/StepNode.tsx` | The graph node that draws each kind of step, and the CGEE badge on a gated decision |
| `src/RouteEdge.tsx` | The graph edge, drawn along ELK's route and coloured by route, with its label drawn by React Flow's edge label renderer and its run count in an edge toolbar callout |
| `src/theme.ts` | The colours of steps and routes, shared by nodes, edges and the minimap, and the dark or light scheme |
| `src/index.css` | The surface colours of the dark and light schemes |
| `src/icons.tsx` | The icons on the run controls and in the menu |
| `src/RunSummary.tsx` | The figures for what has just run, in a panel pinned to the graph's top-left corner |
| `src/KeyValueList.tsx` | The labelled-value list used by the run summary and the decision panel |
| `src/DecisionPanel.tsx` | The side panel for one decision: its input, policy, sources, and every recorded run |
| `src/flags.ts`, `src/FlagsProvider.tsx` | The feature flags |
| `worker/index.ts` | The Worker that answers `/api/data/<path>` from the data store and hands every other request to the static assets |
| `worker-configuration.d.ts` | The Worker's types, generated from `wrangler.jsonc` by `npm run cf-typegen` |
| `wrangler.jsonc` | The Cloudflare configuration: the Worker, the static assets and the `DATA` binding |
