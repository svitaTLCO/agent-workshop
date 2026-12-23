# <service> <old version> → <new version> — <server>, <date and time with zone>

- **Asked by / approved by:** <who, when, on which plan; one line for each new approval>
- **Package:** <file or image, commit, SHA-256; same hash on the server: yes/no>
- **Services touched:** <names> · **not touched:** <names>
- **Drift before preparing:** <none, or files> · **right before the swap:** <none, or files>
- **Previous version kept as:** <image tag and id, or folder>
- **Backup:** <path, size, SHA-256; restored where, records counted> · **final, service stopped:** <path, SHA-256, records>
- **Migration:** <from → to, exit code> · old version works on the new data: <yes/no> · reversible without loss: <yes/no>
- **Rehearsal:** release <result> · rollback <result, seconds> · where
- **Checks from outside:** version <x> · read <what> · refused <what>
- **Downtime:** <seconds>
- **Unchanged after release:** records <before/after> · `.env` <yes/no> · other images <yes/no>
- **Rollback command:** <command>; it loses <nothing, or writes after hh:mm>
- **Not verified:**
- **Keep backup and previous version until:** <event>
