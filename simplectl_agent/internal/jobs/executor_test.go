// Path: simplectl_agent/internal/jobs/executor_test.go
// Description: Validate job execution behavior for the Simplectl agent.
package jobs

import (
	"context"
	"errors"
	"testing"
)

type fakeRunner struct {
	command string
	result  CommandResult
	err     error
}

func (runner *fakeRunner) Run(ctx context.Context, command string) (CommandResult, error) {
	runner.command = command
	if runner.err != nil {
		return CommandResult{}, runner.err
	}
	return runner.result, nil
}

type fakeFetcher struct {
	url   string
	path  string
	bytes int64
	err   error
}

func (fetcher *fakeFetcher) Fetch(ctx context.Context, url string, path string) (int64, error) {
	fetcher.url = url
	fetcher.path = path
	if fetcher.err != nil {
		return 0, fetcher.err
	}
	return fetcher.bytes, nil
}

func TestExecutorRunsCommandJob(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "ok", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	result, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeRunCommand, Spec: map[string]interface{}{}},
	)

	if err == nil {
		t.Fatal("expected error when command missing")
	}

	result, err = executor.Execute(
		context.Background(),
		Job{Type: JobTypeRunCommand, Spec: map[string]interface{}{"command": "echo ok"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "echo ok" {
		t.Fatalf("expected command echo ok, got %s", runner.command)
	}
	if result.Status != StatusCompleted {
		t.Fatalf("expected completed status, got %s", result.Status)
	}
	if len(result.Logs) != 1 || result.Logs[0] != "ok" {
		t.Fatalf("expected log output")
	}
}

func TestExecutorInstallPackageBuildsCommand(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeInstallPackage, Spec: map[string]interface{}{"package": "nginx", "version": "1.2.3"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "sudo apt-get install -y nginx=1.2.3" {
		t.Fatalf("unexpected command: %s", runner.command)
	}
}

func TestExecutorUpdatePackagesUsesDefaultCommand(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeUpdatePackages, Spec: map[string]interface{}{}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "sudo apt-get update -y && sudo apt-get upgrade -y" {
		t.Fatalf("unexpected command: %s", runner.command)
	}
}

func TestExecutorUpdatePackagesUsesSecurityOnlyCommand(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeUpdatePackages, Spec: map[string]interface{}{"security_only": true}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "sudo unattended-upgrade -d" {
		t.Fatalf("unexpected command: %s", runner.command)
	}
}

func TestExecutorRestartServiceBuildsCommand(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeRestartService, Spec: map[string]interface{}{"service": "nginx"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "sudo systemctl restart nginx" {
		t.Fatalf("unexpected command: %s", runner.command)
	}
}

func TestExecutorFetchConfigUsesFetcher(t *testing.T) {
	fetcher := &fakeFetcher{bytes: 42}
	executor := Executor{runner: &fakeRunner{}, fetcher: fetcher}

	result, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeFetchConfig, Spec: map[string]interface{}{"url": "http://cfg", "path": "/etc/app"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if fetcher.url != "http://cfg" || fetcher.path != "/etc/app" {
		t.Fatalf("expected fetcher inputs to match")
	}
	if result.Evidence["bytes"] != int64(42) {
		t.Fatalf("expected evidence bytes")
	}
}

func TestExecutorFetchConfigRequiresURLAndPath(t *testing.T) {
	executor := Executor{runner: &fakeRunner{}, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(context.Background(), Job{Type: JobTypeFetchConfig, Spec: map[string]interface{}{}})

	if err == nil {
		t.Fatal("expected error when url missing")
	}
}

func TestExecutorFetchConfigRequiresPath(t *testing.T) {
	executor := Executor{runner: &fakeRunner{}, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeFetchConfig, Spec: map[string]interface{}{"url": "http://cfg"}},
	)

	if err == nil {
		t.Fatal("expected error when path missing")
	}
}

func TestExecutorFetchConfigReturnsFailureOnFetcherError(t *testing.T) {
	fetcher := &fakeFetcher{err: errors.New("fetch failed")}
	executor := Executor{runner: &fakeRunner{}, fetcher: fetcher}

	result, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeFetchConfig, Spec: map[string]interface{}{"url": "http://cfg", "path": "/etc/app"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if result.Status != StatusFailed {
		t.Fatalf("expected failed status, got %s", result.Status)
	}
}

func TestExecutorRotateSecretsRequiresCommand(t *testing.T) {
	executor := Executor{runner: &fakeRunner{}, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeRotateSecrets, Spec: map[string]interface{}{}},
	)

	if err == nil {
		t.Fatal("expected error when command missing")
	}
}

func TestExecutorRebootUsesDefaultCommand(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 0}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeReboot, Spec: map[string]interface{}{}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if runner.command != "sudo reboot" {
		t.Fatalf("unexpected command: %s", runner.command)
	}
}

func TestExecutorReturnsFailureOnRunnerError(t *testing.T) {
	runner := &fakeRunner{err: errors.New("boom")}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	result, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeRunCommand, Spec: map[string]interface{}{"command": "fail"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if result.Status != StatusFailed {
		t.Fatalf("expected failed status, got %s", result.Status)
	}
}

func TestExecutorReturnsFailureOnNonZeroExit(t *testing.T) {
	runner := &fakeRunner{result: CommandResult{Output: "", ExitCode: 2}}
	executor := Executor{runner: runner, fetcher: &fakeFetcher{}}

	result, err := executor.Execute(
		context.Background(),
		Job{Type: JobTypeRunCommand, Spec: map[string]interface{}{"command": "exit 2"}},
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if result.Status != StatusFailed {
		t.Fatalf("expected failed status, got %s", result.Status)
	}
}

func TestExecutorReturnsErrorForUnknownType(t *testing.T) {
	executor := Executor{runner: &fakeRunner{}, fetcher: &fakeFetcher{}}

	_, err := executor.Execute(context.Background(), Job{Type: "unknown", Spec: map[string]interface{}{}})

	if err == nil {
		t.Fatal("expected error for unknown job type")
	}
}
