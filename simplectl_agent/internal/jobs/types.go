// Path: simplectl_agent/internal/jobs/types.go
// Description: Define job types and interfaces for agent execution.
package jobs

import "context"

const (
	JobTypeInstallPackage = "install_package"
	JobTypeUpdatePackages = "update_packages"
	JobTypeRunCommand     = "run_command"
	JobTypeRestartService = "restart_service"
	JobTypeFetchConfig    = "fetch_config"
	JobTypeRotateSecrets  = "rotate_secrets"
	JobTypeReboot         = "reboot"
)

const (
	StatusCompleted = "completed"
	StatusFailed    = "failed"
)

// Job describes a job to execute locally.
type Job struct {
	ID          string
	Type        string
	Spec        map[string]interface{}
	ExecutionID string
}

// Result captures the execution outcome.
type Result struct {
	Status       string
	ExitCode     int
	Evidence     map[string]interface{}
	Logs         []string
	ErrorMessage string
}

// CommandResult describes command output and status.
type CommandResult struct {
	Output   string
	ExitCode int
}

// CommandRunner runs a shell command for job execution.
type CommandRunner interface {
	Run(ctx context.Context, command string) (CommandResult, error)
}

// Fetcher downloads configuration assets.
type Fetcher interface {
	Fetch(ctx context.Context, url string, path string) (int64, error)
}
