# `orchard team` & `orchard member`

Manage workspaces (teams) and org members.

## Workspaces

```bash
orchard team list
orchard team create QA
orchard team rm qa            # add --yes to skip the prompt
```

## Members

```bash
orchard member list
orchard member invite --role member     # prints a one-time invite token
orchard member role <member-id> admin
orchard member rm   <member-id>
```

Most of these require an org-admin (or workspace-admin) role; the API returns a
clear error otherwise.
