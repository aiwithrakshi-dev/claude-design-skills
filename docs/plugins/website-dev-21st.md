# website-dev-21st: account, costs and what gets published

8 skills from [21st.dev](https://21st.dev). The plugin ships no scripts and no MCP server: the skills drive the `21st`
command line (`npx @21st-dev/cli`, which needs Node.js and network access and takes the current release) or the 21st MCP
tools if you have connected them yourself.

## Account and costs

- Search and previews are free. Getting a component's **code** has a daily quota on the free tier (the `21st-ui` skill says 2 installs
  a day), and a paid component returns its code only after you unlock it.
- **21st AI generation** (`generate`, `iterate`) needs AI enabled on the account and spends AI credits.
- Sign in with `npx @21st-dev/cli login`, which saves a token in `~/.config/21st/auth.json`, or pass an API key with
  `--api-key`, `TWENTYFIRST_TOKEN` or `API_KEY_21ST`. Publishing a theme and managing themes or templates need an API key.
  Keep the key out of your repository.
- The `21st-ui` skill's setup text tells you to set the key "in the plugin configuration (variable `API_KEY_21ST`)". This plugin has
  no configuration to set (`claude plugin configure website-dev-21st@aiwithrakshi` says it has no options) and no MCP server, so
  export `API_KEY_21ST` in your shell for the CLI, or give the key to a 21st MCP connection you set up yourself as its `x-api-key`
  header.

## What changes on your machine

| Command the skills use | Effect |
|---|---|
| `21st add <user>/<slug>` | Writes `components/ui/<slug>.tsx` and installs its npm dependencies with your package manager. |
| `21st init --client <name> --write` | Writes the MCP configuration for that client. |
| `21st install-skill` | Installs the 21st skills globally, apart from this plugin. |
| `21st init --design-context` | Creates the design context the `21st-ui-*` skills read (`.21st/design.json`, `.21st/DESIGN.md`) when neither exists. |
| `21st review <path> --fix` | Edits your files in place, for the fixes `21st-ui-review` calls deterministic. Check the diff. |
| `21st publish <file>` | Validates the component's dependencies, installs and builds it, creates a Studio draft on your 21st account and opens its **CLI Review** in your browser, then waits there (`--no-open` prints the URL instead). |
| `21st open component:<id>` or `draft:<uuid>` | Creates or resumes a draft or review revision on your account and opens it in the browser (`--no-open` only prints the URL). The live component stays as it is until that revision is published. |
| `21st logout` | Clears the saved login. |

The `21st-ui-*` skills also read your design context from `.21st/design.json`, and can record a chosen direction there.

## What becomes public

Publishing is the part to check before you say yes:

- `21st publish` of a component is **public by default**; `--private` keeps it in your team library.
  A published component can be switched back later with `21st edit component:<id> --type component --visibility private`
  (`published` makes it public again).
- A theme published by `21st-design-sync` is public at once: its publish step has no private or unlisted option (that skill says so).
  The `21st-registry` skill lists `21st edit <theme-id> --type theme --visibility private`, which takes a theme out of the public
  library afterwards, so ask for that command if you want it private.
- `21st publish-template` lists a template by URL (a site, a preview image and optionally a price and buy link); it starts as a draft for moderation.
  `21st submit <slug>` asks for catalog review of something you published. Catalog review is separate from whether an item is
  published or private, and the registry skill also lists `21st withdraw <slug>`, `21st resubmit <slug>` and
  `21st remove-from-catalog <slug>` for it.
- `21st profile set` **replaces** your public profile board at `21st.dev/@you` (`--clear` goes back to the classic profile), and
  `21st profile upload` uploads an image whose URL then goes on that board.
- `21st delete` needs `--yes`. It hides a component or a theme (both reversible), and **permanently deletes a template**.
