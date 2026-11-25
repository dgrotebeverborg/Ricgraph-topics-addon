# Noninvasive Explorer integration

Spec: ../specs/2026-11-25-explorer-service-design.md
User authorized add-on installation and automatic service linkage.

- [ ] Baseline suite; failing tests for external drop-in idempotence/removal, unsupported versions/commands, source-preserving launcher, and empty-to-topics transition.
- [ ] Implement launcher, installer and entry points. Replace old source-patching installer with a compatibility entry to the new installer. Add bounded read-only existence check and conditional page body.
- [ ] Full suite and independent review; fix important findings with regression tests. Update installation/rollback docs.
- [ ] Test with original upstream files on a candidate. Restore original server modules, remove earlier helper, configure both service drop-ins, restart. Verify upstream hashes, UI and unchanged graph. Preserve records outside Ricgraph.
