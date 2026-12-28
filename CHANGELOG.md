# Changelog

## 1.1.0

- Codex on Amazon Bedrock is priced. Bedrock names a model `openai.gpt-6.3-astra`, `us.openai.gpt-6.3-astra` or `global.openai.gpt-6.3-astra`, and codexwatch showed all three as unpriced. A `global.` profile costs the same as OpenAI; the other two cost 10% more, as in AWS's price list. Past Bedrock usage is costed on the next scan.
- `codexwatch providers` shows usage per provider (OpenAI, Azure, Amazon Bedrock), every report takes `--provider`, and the dashboard lists the split under "How it ran" when you use more than OpenAI.
- A budget can cover one provider: `codexwatch budget add --usd 60 --every day --scope provider:amazon-bedrock`.
- A chat continued from another one no longer counts the old chat's whole running total as one response of its own. Codex can open such a chat with that total before its first answer, which showed as a single prompt of tens of millions of tokens. The first scan after the upgrade also removes copies of a parent's usage that releases before 1.0.4 stored and 1.0.4 left in place.
- A codexhop provider on Bedrock shows its AWS region where other providers show their host.

## 1.0.4

- A forked session no longer takes over its parent's usage. Codex copies the parent's history into the fork under the time of the copy, and codexwatch filed those responses under the fork, at that time: the tokens were still counted once, but could move to another session, project, provider and day. Each response now stays with the session that made it.
- Copied tool calls and compactions are counted once, and a copied limit reading can no longer pass for the current one.
- The first scan after the upgrade reads the logs you still have once more and corrects what earlier versions stored. History from logs Codex has deleted is kept.
- gpt-6.3-astra is priced, and every price on OpenAI's page was checked again on 2026-12-28. No other price changed.
- Plan limits are weighed at each model's own speed rate: 2 times Standard for Fast and 6 times for Ultrafast on GPT-6.2 and GPT-6.3, where 2.5 and 8 were used for every model.
- A dashboard or tray left running through an upgrade starts itself again on the new version, and an open page reloads (Linux and macOS). Before, the shortcut kept opening the old one until the computer restarted. A dashboard of 1.0.3 or earlier cannot do this: stop it once, or the new one opens on the next port.
- The dashboard shortcut no longer opens the demo, or another person's dashboard on the same computer.
- `autohop`, the tray and the dashboard no longer force a hop through. With codexhop 1.2, a hop while an answer is running changes nothing and says why, and `autohop` tries again on its next run.
- When two versions share one history, the one with the older price list leaves the newer one's costs alone.

## 1.0.3

- The bundled prices are read from OpenAI's pricing page again (as of 2026-12-04). gpt-6.2-astra, gpt-6.2-sol, gpt-6.1-terra, gpt-6-luna and gpt-5.4-mini join the list with their long-context rates, along with gpt-5.5, gpt-5.4, gpt-5.4-pro, gpt-5.4-nano, gpt-5.2-pro, gpt-5-pro, gpt-4.1-mini, gpt-4o, gpt-4o-mini and o3-pro. Fast mode follows the page for each model: gpt-5.5 is 2.5 times Standard, and a model with no Fast price stays at Standard. Ultrafast on GPT-6.2 Astra and Sol is 3 times Standard, the promotional rate OpenAI lists through 2027-02-28, and 6 times from 2027-03-01.
- gpt-5.6-sol follows the page's current list price, $5 in and $30 out; the earlier $4 and $20 was a promotion. Past gpt-5.6-sol usage is costed at the current price.
- Costs follow the prices. Whenever a price changes, through a new release, `codexwatch prices update` or your own `prices.json`, the next scan works out every stored cost again, and `codexwatch reprice` does the same on demand. Rows that another copy of codexwatch stored without a price are costed on the next scan once the list has a price for their model.
- What your plan returned, on the dashboard and the share card, counts the usage on your ChatGPT login. Usage that a provider bills (Azure, say) is left out, because the plan did not pay for it.
- Options given before the command, as in `codexwatch -p 7d models` or `codexwatch --json daily`, apply to it the same as options given after it.
- A day, session or period whose tokens have no published price reads "unpriced" in the status bars, the tray label and menu, the live view, the session lists and the dashboard, in place of $0.00. A period with some unpriced tokens carries a star, as the report tables do. `codexwatch doctor` names the next step for unpriced models and tells you when the bundled list is more than 45 days old.
- `codexwatch prices update` reads the long-context rates LiteLLM keeps inside each model's own row.
- codexhop providers (Azure, Bedrock, any other endpoint) now show beside the accounts in the dashboard, tray, terminal views and MCP server. When codexhop has hopped to one, it is the live entry, as in `codexhop list`; before, codexwatch kept showing the ChatGPT login as live. A provider has no plan windows, so it is never offered as the account with room and autohop never hops to or from it. While one is live, the last plan reading is not shown: the tray label, the status bars and the terminal view show the provider's name and today's value, and the dashboard shows today's and the last 7 days' spend in place of the two plan gauges.

## 1.0.2

- The dashboard serves its own files with fixed content types instead of the system's table. On Windows that table can call `.js` plain text, which the browser then refuses to run.
- The release is built with tools pinned by hash, and the Docker image pins its base image and installs nothing with pip.
- SECURITY.md links the private report form.

## 1.0.1

- `codexwatch-cli` works as a command as well as `codexwatch`, so `uvx codexwatch-cli` runs it without installing anything, and MCP clients can start the server from the package name.
- Published to the official MCP Registry as `io.github.psychofict/codexwatch`, with a `server.json` in the repository.

## 1.0.0

The first release, on PyPI as `codexwatch-cli` (the command is `codexwatch`).

- Reads Codex rollout logs into a local history database, counting each model response once by its response id, so forks, subagents, repeated events and synced copies never add tokens twice. Logs from before per-response records are read from their running totals.
- API-equivalent cost from OpenAI's published prices as of 2026-11-04, with long-context and Fast-tier pricing; models with no price are reported as unpriced rather than $0. Optional LiteLLM price list and your own overrides.
- Plan limits from the readings in the logs: both windows, burn rate, when a window fills, and usage since its reset, with no login or network call.
- Quota forensics: dollars of usage per percent of each window and day, and rises the local logs cannot explain.
- Reports per day, week, month, project, model, session, tool, client, tier, effort, machine and subagent; turn latency per model; a weekday-by-hour map; CSV and JSON export.
- A web dashboard on 127.0.0.1, light and dark, phone to desktop. A second launch opens the one already running.
- On Linux, an app-menu entry with its own icon and an optional desktop shortcut (`install.sh --desktop`).
- A share card (SVG and PNG) that leads with what your plan returned and leaves project names off by default.
- Status-bar output for SwiftBar, xbar, waybar, polybar, i3blocks, tmux and shell prompts; a Linux tray; desktop notifications.
- An MCP server for Codex and Claude Code.
- Budgets in dollars, tokens or plan percent, with alerts.
- codexhop support: every account's reading, the account behind each window, and an opt-in autohop that is a dry run unless asked.
- Logs from several machines in one history.
- `codexwatch demo`, on invented data.
