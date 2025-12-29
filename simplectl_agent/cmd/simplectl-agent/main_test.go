// Path: simplectl_agent/cmd/simplectl-agent/main_test.go
// Description: Validate agent CLI parsing and bootstrapping.
package main

import (
	"context"
	"errors"
	"os"
	"strings"
	"testing"

	"simplectl-agent/internal/config"
)

type fakeRunner struct {
	err error
	ran bool
}

func (runner *fakeRunner) Run(ctx context.Context) error {
	runner.ran = true
	return runner.err
}

func TestRunUsesEnvDefault(t *testing.T) {
	env := map[string]string{"SIMPLECTL_CONFIG_PATH": "/tmp/env.json"}
	captured := ""
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			captured = path
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return &fakeRunner{}, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{}, env, deps)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if captured != "/tmp/env.json" {
		t.Fatalf("expected env config path, got %s", captured)
	}
}

func TestRunFlagOverridesEnv(t *testing.T) {
	env := map[string]string{"SIMPLECTL_CONFIG_PATH": "/tmp/env.json"}
	captured := ""
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			captured = path
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return &fakeRunner{}, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{"--config", "/tmp/flag.json"}, env, deps)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if captured != "/tmp/flag.json" {
		t.Fatalf("expected flag config path, got %s", captured)
	}
}

func TestRunReturnsErrorOnLoadFailure(t *testing.T) {
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			return config.Config{}, errors.New("load")
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return &fakeRunner{}, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{}, nil, deps)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsErrorOnBuildFailure(t *testing.T) {
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return nil, errors.New("build")
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{}, nil, deps)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsErrorWhenRunnerMissing(t *testing.T) {
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return nil, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{}, nil, deps)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsErrorOnRunnerFailure(t *testing.T) {
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return &fakeRunner{err: errors.New("run")}, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{}, nil, deps)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestRunReturnsErrorOnInvalidFlags(t *testing.T) {
	deps := dependencies{
		loadConfig: func(path string) (config.Config, error) {
			return config.Config{}, nil
		},
		buildAgent: func(cfg config.Config) (runner, error) {
			return &fakeRunner{}, nil
		},
		notifyContext: func() (context.Context, context.CancelFunc) {
			return context.WithCancel(context.Background())
		},
	}

	err := run([]string{"--unknown"}, nil, deps)

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestMainExitsOnRunError(t *testing.T) {
	originalRun := runFunc
	originalExit := exitFunc
	originalDeps := dependenciesProvider
	originalStderr := stderrWriter
	defer func() {
		runFunc = originalRun
		exitFunc = originalExit
		dependenciesProvider = originalDeps
		stderrWriter = originalStderr
	}()

	exitCode := 0
	stderr := &strings.Builder{}
	runFunc = func(args []string, env map[string]string, deps dependencies) error {
		return errors.New("fail")
	}
	exitFunc = func(code int) { exitCode = code }
	dependenciesProvider = func() dependencies { return dependencies{} }
	stderrWriter = stderr

	main()

	if exitCode != 1 {
		t.Fatalf("expected exit code 1, got %d", exitCode)
	}
	if !strings.Contains(stderr.String(), "simplectl-agent error") {
		t.Fatalf("expected error output to be written")
	}
}

func TestMainDoesNotExitOnSuccess(t *testing.T) {
	originalRun := runFunc
	originalExit := exitFunc
	originalDeps := dependenciesProvider
	defer func() {
		runFunc = originalRun
		exitFunc = originalExit
		dependenciesProvider = originalDeps
	}()

	exitCalled := false
	runFunc = func(args []string, env map[string]string, deps dependencies) error { return nil }
	exitFunc = func(code int) { exitCalled = true }
	dependenciesProvider = func() dependencies { return dependencies{} }

	main()

	if exitCalled {
		t.Fatal("expected exit not to be called")
	}
}

func TestDefaultDependenciesAreSet(t *testing.T) {
	deps := defaultDependencies()

	if deps.loadConfig == nil || deps.buildAgent == nil || deps.notifyContext == nil {
		t.Fatal("expected dependencies to be initialized")
	}
	_, _ = deps.loadConfig("/no/such/file.json")
	_, _ = deps.buildAgent(config.Config{})
	ctx, cancel := deps.notifyContext()
	cancel()
	if ctx == nil {
		t.Fatal("expected context")
	}
}

func TestResolveConfigPathUsesOSValue(t *testing.T) {
	if err := os.Setenv("SIMPLECTL_CONFIG_PATH", "/tmp/os.json"); err != nil {
		t.Fatalf("set env failed: %v", err)
	}
	defer os.Unsetenv("SIMPLECTL_CONFIG_PATH")

	path := resolveConfigPath(nil)

	if path != "/tmp/os.json" {
		t.Fatalf("expected os env path, got %s", path)
	}
}

func TestResolveConfigPathUsesDefaultWhenUnset(t *testing.T) {
	os.Unsetenv("SIMPLECTL_CONFIG_PATH")

	path := resolveConfigPath(map[string]string{})

	if path != defaultConfigPath {
		t.Fatalf("expected default path, got %s", path)
	}
}
