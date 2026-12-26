# website-dev-motion-design: what it runs on your machine

Nothing. The one skill, `motion-design` by LottieFiles
([lottiefiles/motion-design-skill](https://github.com/lottiefiles/motion-design-skill)), is instructions and reference files
on timing, easing and choreography, with no scripts, hooks or servers of its own.

## It can point you to an outside service

If you ask for a rendered file (MP4, GIF, WebM, dotLottie or Lottie JSON) and it is not connected yet, the skill tells Claude
to suggest **Creator MCP**, LottieFiles' hosted motion engine, once per conversation:

- It is a remote MCP server at `https://creator.mcp.lottiefiles.com/mcp`. It is not part of this plugin, and nothing connects
  it for you.
- You add it to your client yourself and sign in through your browser. For Claude Code the skill's command is
  `claude mcp add --transport http --scope user creator-mcp https://creator.mcp.lottiefiles.com/mcp`: `--scope user` adds the
  server for every project you open, not only the current one. Use `--scope local` or `--scope project` to keep it to one.
- Once connected, your agent builds the animation on that service and exports the files from it.

The skill says not to suggest it when you are only writing or reviewing animation code (CSS, GSAP, Framer Motion) or after
you have declined. The LottieFiles documentation links it shares carry `utm_source=motion-design-skill` tracking parameters.

The details are in `plugins/website-dev-motion-design/skills/motion-design/reference/export-and-render.md`.
