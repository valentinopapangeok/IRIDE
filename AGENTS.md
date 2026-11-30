# IRIDE monorepo

This repository contains operational applications, evidence, validation code and
shared tools. Read the nearest nested `AGENTS.md` before changing a component.

- Do not commit credentials, provider downloads, validation caches, databases,
  virtual environments or workstation-specific configuration.
- Access buckets from the WSL Linux session. Run the existing bucket or
  validation tools there so they use that session's configured credentials.
- Preserve operational evidence and workbook provenance.
- Keep product repositories independently versioned and deployed.
- Input-availability automation must keep local config and GitHub Actions secret
  behaviour aligned.
- Run tests from the component directory and scope changes to the affected area.

## Protocol routing

Read the applicable protocol in `docs/protocols/` before operating on a product
repository:

- `CAP_PROTOCOL.md` before any product branch or product-code change.
- `PCUP_PROTOCOL.md` for `prefect-common` updates. CAP is required first.
- `VPP_PROTOCOL.md` for Dockerfile vulnerability remediation.
- `VFP_PROTOCOL.md` when refreshing a named frozen product fork.
- `TBP_PROTOCOL.md` only for an explicitly authorized GitLab-to-TFS backup.

Keep protocol work isolated to the target product repository. Do not apply
deployment, backup, freeze, or vulnerability-remediation flows to the monorepo
without a request that names that operation.
