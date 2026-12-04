when: reasoning about the Organization/Tenant/Folder hierarchy or robot, folder or asset types

## Key Concepts

### UiPath Platform Hierarchy

Organization → Tenant(s) → Folder(s) (Orchestrator logical containers), containing:
- Processes: published automation packages
- Assets: key-value configuration (Text, Bool, Integer, Credential, Secret)
- Queues: work item queues for distributed processing
- Jobs: running/completed process executions
- Triggers: event-based or queue-based job triggers
- Schedules: time-based job scheduling (cron)
- Storage Buckets: file storage for automation data
- Machines: robot execution environments
- Robots: attended/unattended execution agents

### Robot Types

- **Attended**: Runs alongside a human user, triggered via UiPath Assistant; used for front-office and user-assisted automation.
- **Unattended**: Runs autonomously in virtual environments, managed by Orchestrator; used for back-office, scheduled, and 24/7 operations.

### Folder Types

- **Standard**: Default folder for organizing automations
- **Personal**: User-specific workspace
- **Virtual**: Logical grouping without physical separation
- **Solution**: Folder created by solution deployment
- **DebugSolution**: Debug variant of a solution folder

### Asset Types

- **Text**: Plain text value
- **Bool**: Boolean (true/false)
- **Integer**: Numeric integer value
- **Credential**: Username + password pair
- **Secret**: Encrypted secret value
- **DBConnectionString**: Database connection string
- **HttpConnectionString**: HTTP connection string
- **WindowsCredential**: Windows credential pair