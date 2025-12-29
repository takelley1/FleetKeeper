// Path: simplectl_agent/internal/metrics/runner.go
// Description: Provide a command runner for service status checks.
package metrics

import (
	"os/exec"
)

// CommandRunner executes system commands and returns output.
type CommandRunner interface {
	Run(name string, args ...string) (string, error)
}

// SystemCommandRunner executes commands on the host.
type SystemCommandRunner struct{}

// Run executes a command and returns combined output.
func (SystemCommandRunner) Run(name string, args ...string) (string, error) {
	command := exec.Command(name, args...)
	output, err := command.CombinedOutput()
	return string(output), err
}
