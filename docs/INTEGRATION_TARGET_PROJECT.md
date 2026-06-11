# Example Project Integration Notes

Atlas is standalone. This document describes a generic client-project integration
pattern that can be applied to any target repo.

Boundaries:

- Atlas does not mutate the target project.
- The target project may request research tasks later through MCP.
- The target project must not auto-promote Atlas claims.
- Atlas source reviews can classify target project files as `full_copy`, `copy_edit`,
  `adapt_pattern`, `reference_only`, or `reject`.
