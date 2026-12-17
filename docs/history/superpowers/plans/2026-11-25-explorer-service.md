# Noninvasive Explorer integration

Spec: ../specs/2026-11-25-explorer-service-design.md
User authorized add-on installation and automatic service linkage.

- [x] Baseline suite; failing tests for external drop-in idempotence/removal, unsupported versions/commands, source-preserving launcher, and empty-to-topics transition.
- [x] Implement launcher, installer and entry points. Replace old source-patching installer with a compatibility entry to the new installer. Add bounded read-only existence check and conditional page body.
- [x] Full suite and independent review; fix important findings with regression tests. Update installation/rollback docs.
- [x] Test with original upstream files on a candidate. Restore original server modules, remove earlier helper, configure both service drop-ins, restart. Verify upstream hashes, UI and unchanged graph. Preserve records outside Ricgraph.

Baseline205passed/18opt-in skipped; final212passed/18skipped locally and on server Python3.11. The initial restricted local run could not bind test HTTP sockets; the approved Python runner executed the same suite successfully. Important review fixes: symlinked predictable temp files (secure unique temp + atomic replacement), conflicting effective ExecStart fragments (refuse before writing), upstream bytecode writes (disabled before imports). All reproduced with failing tests before fixes; suite green afterward. Additional tests preserve symlinked unit placement and existing systemd specifiers.

Candidate used exact upstream3.5 main/topics files and blocked model imports. Live search, AND selection, details and paging passed. Deployment restored original upstream source hashes (a6256cf… main,31d1f1b… topics), removed earlier native helper/source-hook backup from Ricgraph, and retained original unit files byte-for-byte. Only owned external service drop-ins link the add-on. Browser search/selection/detail passed with no JS/network errors. Graph counts stayed1164555 nodes including control /4921044 relationships; original classification export SHA256 remainede3597c6a…. Temporary candidate and SSH tunnel stopped. Server evidence: /home/dgrotebeve/apps/ricgraph-topics-service-20261125/final-verification.json. Installed code commit368cb71.
