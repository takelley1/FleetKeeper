// Path: simplectl_agent/internal/api/types.go
// Description: Define payloads and response types for agent API calls.
package api

// RegisterPayload carries agent registration metadata.
type RegisterPayload struct {
	Hostname     string `json:"hostname"`
	Environment  string `json:"environment"`
	AgentVersion string `json:"agent_version"`
}

// HeartbeatPayload carries heartbeat status data.
type HeartbeatPayload struct {
	Hostname string `json:"hostname"`
	Status   string `json:"status"`
}

// MetricsPayload carries metrics reported by the agent.
type MetricsPayload struct {
	Hostname               string            `json:"hostname"`
	CPUPercent             float64           `json:"cpu_percent"`
	MemoryPercent          float64           `json:"memory_percent"`
	DiskPercent            float64           `json:"disk_percent"`
	Load1                  float64           `json:"load_1"`
	PackagesPendingUpdates int               `json:"packages_pending_updates"`
	CPUCores               int               `json:"cpu_cores"`
	TotalMemoryBytes       uint64            `json:"total_memory_bytes"`
	DiskTotalBytes         uint64            `json:"disk_total_bytes"`
	DiskUsedBytes          uint64            `json:"disk_used_bytes"`
	DiskReadBytes          uint64            `json:"disk_read_bytes"`
	DiskWriteBytes         uint64            `json:"disk_write_bytes"`
	OSVersion              string            `json:"os_version"`
	PackageVersions        map[string]string `json:"package_versions"`
	ProcessHealth          map[string]bool   `json:"process_health"`
	ServiceStatus          map[string]bool   `json:"service_status"`
	AgentVersion           string            `json:"agent_version"`
	LastUpdateAt           string            `json:"last_update_at"`
}

// Job represents a job payload returned by the server.
type Job struct {
	ID          string                 `json:"id"`
	Type        string                 `json:"type"`
	Spec        map[string]interface{} `json:"spec"`
	ExecutionID string                 `json:"execution_id"`
	Signature   string                 `json:"signature"`
	Message     string                 `json:"message"`
}

// LogPayload carries log lines for a job.
type LogPayload struct {
	Hostname string `json:"hostname"`
	Log      string `json:"log"`
}

// CompletePayload carries job completion data.
type CompletePayload struct {
	Hostname     string                 `json:"hostname"`
	Status       string                 `json:"status"`
	ExitCode     int                    `json:"exit_code"`
	Evidence     map[string]interface{} `json:"evidence"`
	ErrorMessage string                 `json:"error_message"`
}

// AckPayload carries hostname metadata for job acknowledgement.
type AckPayload struct {
	Hostname string `json:"hostname"`
}
