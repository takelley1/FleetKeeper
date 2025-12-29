// Path: simplectl_agent/internal/jobs/runner.go
// Description: Execute shell commands for job handlers.
package jobs

import (
	"context"
	"os/exec"
)

// ShellRunner executes commands via the system shell.
type ShellRunner struct{}

// Run executes a shell command and captures output.
func (ShellRunner) Run(ctx context.Context, command string) (CommandResult, error) {
	cmd := exec.CommandContext(ctx, "/bin/sh", "-c", command)
	output, err := cmd.CombinedOutput()
	exitCode := 0
	if err != nil {
		if exitError, ok := err.(*exec.ExitError); ok {
			exitCode = exitError.ExitCode()
		} else {
			exitCode = 1
		}
	}
	return CommandResult{Output: string(output), ExitCode: exitCode}, err
}
