# What each plugin runs on your machine

Read this before installing: most plugins are instructions only, and a few run scripts, call outside services or can
publish things. Each page below says what a plugin needs and what to watch for.

| Plugin | Worth knowing first |
|---|---|
| [`website-dev-21st`](website-dev-21st.md) | Uses the 21st.dev CLI and an account; component publishing is public by default. |
| [`website-dev-design-taste`](website-dev-design-taste.md) | Declares a Stop hook that can keep Claude working until a page passes its checks. |
| [`website-dev-dimensional-drawing`](website-dev-dimensional-drawing.md) | Rendering the film outside claude.ai needs ffmpeg and downloads Chromium. |
| [`website-dev-frontend-slides`](website-dev-frontend-slides.md) | Its deploy script publishes your deck at a public URL. |
| [`website-dev-mengto-collection`](website-dev-mengto-collection.md) | Written for its author's setup; one skill says to push and publish without asking. |
| [`website-dev-motion-design`](website-dev-motion-design.md) | Suggests connecting LottieFiles' hosted Creator MCP when you ask for a video or Lottie file. |
| [`website-dev-oil-ui`](website-dev-oil-ui.md) | Optional image generation spends paid credits; checks for updates online. |
| [`website-dev-stageshow`](website-dev-stageshow.md) | Filming needs Chrome; includes brand artwork the MIT license does not cover. |
| [`website-dev-ui-polish`](website-dev-ui-polish.md) | Runs `npx` packages and can fetch further skills from a registry. |

## Plugins without a page

`website-dev-emil-motion`, `website-dev-framer-motion`, `website-dev-gsap`, `website-dev-interface-guidelines` and
`website-dev-ux-product` ship no scripts, hooks or servers: they are instructions and reference files. Claude may still
install ordinary npm packages in your project while following them (`animate-expo`, for one, says to use
`npx expo install`).

One skill in `website-dev-emil-motion` reaches outside the project: `learn-taste`, which only runs when you call it. It reads
the current conversation and, if you name earlier sessions, their transcripts under `~/.claude/projects/`. It then proposes
rules and writes them to `DESIGN.md`, a project skill or a lint check only after you approve them.

A second one, `improve-animations`, stays inside the project but writes files there. Its audit plans go into a `plans/` folder (`animation-plans/` if
`plans/` already holds something else), and by its own rules it changes no source code. Only `improve-animations execute <plan>`
edits source: it hands the plan to a subagent that works in an isolated worktree, then reviews the diff.

Two more `website-dev-emil-motion` skills add files to the project while they work. `prototype` (it only runs when you call
it by name) builds a picker page for its variants: a `/prototypes/<slug>` route in a project with a dev server, or one
standalone HTML file otherwise. It deletes the page once you pick a winner, unless you ask to keep it. `break-ui`, which Claude
may start on its own when you ask to stress-test a component, puts a worst-case data fixture next to the demo data and adds a
dev-only switch between them (a `?data=worst` URL parameter, or a prototype route). It keeps the fixture afterwards unless you
say otherwise.

Many skills in `website-dev-ux-product` (59 files) point to `docs/orchestration-policy.md`, sometimes with a section number
such as §9, for which audit lenses to run and how skills hand over to each other. That file is not in the plugin or in this
repository, so Claude has nothing to open there: only the instructions in the skill itself apply.

`website-dev-shadcn-mcp` has no skills: it starts `npx shadcn@latest mcp` on your computer. `@latest` pins no version, so the
shadcn release that runs is whichever one npm calls `latest` when the server starts, and the first start downloads it. Its
[own README](../../plugins/website-dev-shadcn-mcp/README.md) covers what else that needs.

The all-in-one `website-dev-skills` bundle holds the skills of every plugin above, so the same notes apply to it. It holds
skills only, so it leaves out the `website-dev-shadcn-mcp` connector: install that plugin on its own if you want the shadcn
server.
