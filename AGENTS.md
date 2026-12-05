# Repository instructions for coding agents

These instructions apply to the whole repository.

## Changelog required for every commit

Before creating **every commit**, add or update an entry in the root
[`CHANGELOG.md`](CHANGELOG.md). This includes documentation-only, test-only,
configuration, and revert commits. Do not make a commit whose changes have no
matching changelog entry.

Write the entry so a reader can understand the change without opening the
diff. Include:

1. **Tackled:** the concrete task or behavior addressed.
2. **Problem and service:** the previous failure or limitation in detail, and
   the affected service, process, integration, or component (for example,
   Isaac Sim Kit, its ROS 2 Bridge, Fast DDS across Windows/WSL, the rover ROS
   container, or a documentation workflow). If more than one service was
   involved, name each one's role.
3. **Fix:** the implementation or operational change that resolved the
   problem, including the important files or settings.
4. **Verification and limits:** the check performed, result, and any material
   scenario that remains unverified. Do not describe a test as live when it
   used a mock or an offline stage.

Keep entries under **Unreleased** until a release is named. Date each entry
using the project's local date, and add a distinct entry for each commit,
even when several commits address the same issue. Review the changelog entry
when amending a commit so its description still matches the final diff.

## Documentation and runtime evidence

Follow [`docs/documentation-conventions.md`](docs/documentation-conventions.md)
for current versus historical behavior, source ownership, and measured versus
configured rates. The canonical scene is
`scenes/CAMERASYNCSSMOETIMES.usd`; temporary Kit edits and generated sand
scenes are not evidence of a saved-scene change. Use the repository-defined
Isaac Sim MCP in `.agents/mcp_config.json` for live Isaac inspection or
control, and record the launch mode and test duration with performance claims.

## Review documentation with code changes

Whenever changing code, scene assets, or configuration, check the affected
Markdown files before committing. Review the root README, relevant subsystem
guides under `docs/`, launch and runbooks, interface contracts, and nearby
component READMEs as applicable. Update any page whose description of current
behavior, commands, settings, ownership, requirements, or verification would
otherwise become outdated, and include those updates in the same commit.
Keep historical measurements dated and do not present an untested change as
live-verified. The changelog requirement above still applies to every commit.
