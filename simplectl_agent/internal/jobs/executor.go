// Path: simplectl_agent/internal/jobs/executor.go
// Description: Execute agent jobs and return normalized results.
package jobs

import (
	"context"
	"errors"
	"fmt"
	"strings"
)

// Executor handles job execution.
type Executor struct {
	runner  CommandRunner
	fetcher Fetcher
}

// NewExecutor builds an Executor with defaults when dependencies are nil.
func NewExecutor(runner CommandRunner, fetcher Fetcher) *Executor {
	if runner == nil {
		runner = ShellRunner{}
	}
	if fetcher == nil {
		fetcher = HTTPFetcher{}
	}
	return &Executor{runner: runner, fetcher: fetcher}
}

// Execute runs the job and returns the result.
func (executor Executor) Execute(ctx context.Context, job Job) (Result, error) {
	switch job.Type {
	case JobTypeInstallPackage:
		return executor.runCommandJob(ctx, job, buildInstallCommand)
	case JobTypeUpdatePackages:
		return executor.runCommandJob(ctx, job, buildUpdatePackagesCommand)
	case JobTypeRunCommand:
		return executor.runCommandJob(ctx, job, commandFromSpec)
	case JobTypeRestartService:
		return executor.runCommandJob(ctx, job, buildRestartCommand)
	case JobTypeFetchConfig:
		return executor.fetchConfig(ctx, job)
	case JobTypeRotateSecrets:
		return executor.runCommandJob(ctx, job, commandFromSpec)
	case JobTypeReboot:
		return executor.runCommandJob(ctx, job, buildRebootCommand)
	default:
		return Result{}, fmt.Errorf("unsupported job type: %s", job.Type)
	}
}

func (executor Executor) runCommandJob(
	ctx context.Context,
	job Job,
	builder func(map[string]interface{}) (string, error),
) (Result, error) {
	command, err := builder(job.Spec)
	if err != nil {
		return Result{}, err
	}
	result, err := executor.runner.Run(ctx, command)
	if err != nil {
		return Result{
			Status:       StatusFailed,
			ExitCode:     result.ExitCode,
			Logs:         splitLogs(result.Output),
			ErrorMessage: err.Error(),
		}, nil
	}
	status := StatusCompleted
	if result.ExitCode != 0 {
		status = StatusFailed
	}
	return Result{
		Status:   status,
		ExitCode: result.ExitCode,
		Logs:     splitLogs(result.Output),
	}, nil
}

func (executor Executor) fetchConfig(ctx context.Context, job Job) (Result, error) {
	urlValue, ok := stringFromSpec(job.Spec, "url")
	if !ok {
		return Result{}, errors.New("fetch_config requires url")
	}
	pathValue, ok := stringFromSpec(job.Spec, "path")
	if !ok {
		return Result{}, errors.New("fetch_config requires path")
	}
	bytesWritten, err := executor.fetcher.Fetch(ctx, urlValue, pathValue)
	if err != nil {
		return Result{Status: StatusFailed, ErrorMessage: err.Error()}, nil
	}
	return Result{
		Status: StatusCompleted,
		Evidence: map[string]interface{}{
			"path":  pathValue,
			"bytes": bytesWritten,
		},
	}, nil
}

func commandFromSpec(spec map[string]interface{}) (string, error) {
	command, ok := stringFromSpec(spec, "command")
	if !ok {
		return "", errors.New("command is required")
	}
	return command, nil
}

func buildInstallCommand(spec map[string]interface{}) (string, error) {
	if command, ok := stringFromSpec(spec, "command"); ok {
		return command, nil
	}
	packageName, ok := stringFromSpec(spec, "package")
	if !ok {
		return "", errors.New("install_package requires package")
	}
	version, hasVersion := stringFromSpec(spec, "version")
	if hasVersion {
		return fmt.Sprintf("sudo apt-get install -y %s=%s", packageName, version), nil
	}
	return fmt.Sprintf("sudo apt-get install -y %s", packageName), nil
}

func buildRestartCommand(spec map[string]interface{}) (string, error) {
	if command, ok := stringFromSpec(spec, "command"); ok {
		return command, nil
	}
	serviceName, ok := stringFromSpec(spec, "service")
	if !ok {
		return "", errors.New("restart_service requires service")
	}
	return fmt.Sprintf("sudo systemctl restart %s", serviceName), nil
}

func buildRebootCommand(spec map[string]interface{}) (string, error) {
	if command, ok := stringFromSpec(spec, "command"); ok {
		return command, nil
	}
	return "sudo reboot", nil
}

func buildUpdatePackagesCommand(spec map[string]interface{}) (string, error) {
	if command, ok := stringFromSpec(spec, "command"); ok {
		return command, nil
	}
	if boolFromSpec(spec, "security_only") {
		return "sudo unattended-upgrade -d", nil
	}
	return "sudo apt-get update -y && sudo apt-get upgrade -y", nil
}

func stringFromSpec(spec map[string]interface{}, key string) (string, bool) {
	raw, ok := spec[key]
	if !ok {
		return "", false
	}
	value, ok := raw.(string)
	return strings.TrimSpace(value), ok && strings.TrimSpace(value) != ""
}

func boolFromSpec(spec map[string]interface{}, key string) bool {
	raw, ok := spec[key]
	if !ok {
		return false
	}
	switch value := raw.(type) {
	case bool:
		return value
	case string:
		normalized := strings.TrimSpace(strings.ToLower(value))
		return normalized == "true" || normalized == "1" || normalized == "yes"
	default:
		return false
	}
}

func splitLogs(output string) []string {
	lines := []string{}
	for _, line := range strings.Split(output, "\n") {
		trimmed := strings.TrimSpace(line)
		if trimmed != "" {
			lines = append(lines, trimmed)
		}
	}
	return lines
}
