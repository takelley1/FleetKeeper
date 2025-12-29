// Path: simplectl_agent/internal/config/config_test.go
// Description: Cover config parsing and validation for the Simplectl agent.
package config

import (
	"os"
	"path/filepath"
	"testing"
)

func writeTempConfig(t *testing.T, contents string) string {
	t.Helper()
	tempDir := t.TempDir()
	path := filepath.Join(tempDir, "agent.json")
	if err := os.WriteFile(path, []byte(contents), 0o600); err != nil {
		t.Fatalf("write config: %v", err)
	}
	return path
}

func TestLoadAppliesDefaults(t *testing.T) {
	path := writeTempConfig(
		t,
		"{\"server_url\":\"http://localhost:8000\",\"identity_token\":\"token\"}",
	)

	cfg, err := Load(path)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if cfg.PollIntervalSeconds != DefaultPollIntervalSeconds {
		t.Fatalf("expected poll interval %d, got %d", DefaultPollIntervalSeconds, cfg.PollIntervalSeconds)
	}
	if cfg.MetricsIntervalSeconds != DefaultMetricsIntervalSeconds {
		t.Fatalf("expected metrics interval %d, got %d", DefaultMetricsIntervalSeconds, cfg.MetricsIntervalSeconds)
	}
	if cfg.StatePath != DefaultStatePath {
		t.Fatalf("expected state path %s, got %s", DefaultStatePath, cfg.StatePath)
	}
	if len(cfg.PackageNames) != len(DefaultPackageNames) {
		t.Fatalf("expected default package names")
	}
	for index, name := range DefaultPackageNames {
		if cfg.PackageNames[index] != name {
			t.Fatalf("expected package name %s", name)
		}
	}
}

func TestLoadRejectsMissingRequiredFields(t *testing.T) {
	path := writeTempConfig(t, "{\"server_url\":\"http://localhost:8000\"}")

	_, err := Load(path)

	if err == nil {
		t.Fatal("expected error for missing required fields")
	}
}

func TestLoadRejectsInvalidIntervals(t *testing.T) {
	path := writeTempConfig(
		t,
		"{\"server_url\":\"http://localhost:8000\",\"identity_token\":\"token\",\"poll_interval_seconds\":-1}",
	)

	_, err := Load(path)

	if err == nil {
		t.Fatal("expected error for invalid poll interval")
	}
}

func TestLoadParsesConfiguredValues(t *testing.T) {
	path := writeTempConfig(
		t,
		"{\"server_url\":\"http://localhost:8000\",\"identity_token\":\"token\",\"agent_version\":\"1.2.3\",\"hostname\":\"example-host\",\"environment\":\"staging\",\"poll_interval_seconds\":12,\"metrics_interval_seconds\":21,\"process_names\":[\"nginx\"],\"service_names\":[\"sshd\"],\"package_names\":[\"curl\"],\"state_path\":\"/tmp/simplectl/state.json\",\"log_level\":\"debug\"}",
	)

	cfg, err := Load(path)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if cfg.AgentVersion != "1.2.3" {
		t.Fatalf("expected agent version, got %s", cfg.AgentVersion)
	}
	if cfg.Hostname != "example-host" {
		t.Fatalf("expected hostname, got %s", cfg.Hostname)
	}
	if cfg.Environment != "staging" {
		t.Fatalf("expected environment, got %s", cfg.Environment)
	}
	if len(cfg.ProcessNames) != 1 || cfg.ProcessNames[0] != "nginx" {
		t.Fatalf("expected process names to include nginx")
	}
	if len(cfg.ServiceNames) != 1 || cfg.ServiceNames[0] != "sshd" {
		t.Fatalf("expected service names to include sshd")
	}
	if len(cfg.PackageNames) != 1 || cfg.PackageNames[0] != "curl" {
		t.Fatalf("expected package names to include curl")
	}
	if cfg.StatePath != "/tmp/simplectl/state.json" {
		t.Fatalf("expected state path, got %s", cfg.StatePath)
	}
	if cfg.LogLevel != "debug" {
		t.Fatalf("expected log level debug, got %s", cfg.LogLevel)
	}
}

func TestLoadReturnsErrorOnMissingFile(t *testing.T) {
	_, err := Load("/no/such/file.json")

	if err == nil {
		t.Fatal("expected error for missing file")
	}
}

func TestLoadReturnsErrorOnInvalidJSON(t *testing.T) {
	path := writeTempConfig(t, "{invalid-json")

	_, err := Load(path)

	if err == nil {
		t.Fatal("expected error for invalid JSON")
	}
}

func TestValidateRejectsMissingIdentityToken(t *testing.T) {
	cfg := Config{ServerURL: "http://localhost"}

	err := cfg.validate()

	if err == nil {
		t.Fatal("expected error for missing identity token")
	}
}

func TestValidateRejectsMissingServerURL(t *testing.T) {
	cfg := Config{IdentityToken: "token"}

	err := cfg.validate()

	if err == nil {
		t.Fatal("expected error for missing server url")
	}
}

func TestValidateRejectsInvalidMetricsInterval(t *testing.T) {
	cfg := Config{
		ServerURL:              "http://localhost",
		IdentityToken:          "token",
		PollIntervalSeconds:    10,
		MetricsIntervalSeconds: -1,
	}

	err := cfg.validate()

	if err == nil {
		t.Fatal("expected error for invalid metrics interval")
	}
}

func TestValidateReturnsNilForValidConfig(t *testing.T) {
	cfg := Config{
		ServerURL:              "http://localhost",
		IdentityToken:          "token",
		PollIntervalSeconds:    10,
		MetricsIntervalSeconds: 10,
	}

	err := cfg.validate()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
}

func TestValidationErrorString(t *testing.T) {
	err := ValidationError{Message: "bad"}

	if err.Error() == "" {
		t.Fatal("expected error string")
	}
}
