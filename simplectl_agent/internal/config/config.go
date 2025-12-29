// Path: simplectl_agent/internal/config/config.go
// Description: Load and validate configuration for the Simplectl agent.
package config

import (
	"encoding/json"
	"fmt"
	"os"
)

const (
	DefaultPollIntervalSeconds    = 15
	DefaultMetricsIntervalSeconds = 30
	DefaultStatePath              = "/var/lib/simplectl/agent_state.json"
	DefaultEnvironment            = "production"
	DefaultAgentVersion           = "0.1.0"
	DefaultLogLevel               = "info"
)

var DefaultPackageNames = []string{"openssh-server", "curl", "systemd"}

// Config holds runtime settings for the Simplectl agent.
type Config struct {
	ServerURL              string   `json:"server_url"`
	IdentityToken          string   `json:"identity_token"`
	AgentVersion           string   `json:"agent_version"`
	Hostname               string   `json:"hostname"`
	Environment            string   `json:"environment"`
	PollIntervalSeconds    int      `json:"poll_interval_seconds"`
	MetricsIntervalSeconds int      `json:"metrics_interval_seconds"`
	ProcessNames           []string `json:"process_names"`
	ServiceNames           []string `json:"service_names"`
	PackageNames           []string `json:"package_names"`
	StatePath              string   `json:"state_path"`
	LogLevel               string   `json:"log_level"`
}

// Load reads and validates the agent configuration file.
func Load(path string) (Config, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return Config{}, err
	}
	cfg := Config{}
	if err := json.Unmarshal(raw, &cfg); err != nil {
		return Config{}, err
	}
	cfg.applyDefaults()
	if err := cfg.validate(); err != nil {
		return Config{}, err
	}
	return cfg, nil
}

func (cfg *Config) applyDefaults() {
	if cfg.PollIntervalSeconds == 0 {
		cfg.PollIntervalSeconds = DefaultPollIntervalSeconds
	}
	if cfg.MetricsIntervalSeconds == 0 {
		cfg.MetricsIntervalSeconds = DefaultMetricsIntervalSeconds
	}
	if cfg.StatePath == "" {
		cfg.StatePath = DefaultStatePath
	}
	if cfg.Environment == "" {
		cfg.Environment = DefaultEnvironment
	}
	if cfg.AgentVersion == "" {
		cfg.AgentVersion = DefaultAgentVersion
	}
	if cfg.LogLevel == "" {
		cfg.LogLevel = DefaultLogLevel
	}
	if cfg.PackageNames == nil {
		cfg.PackageNames = defaultPackageNames()
	}
}

func defaultPackageNames() []string {
	names := make([]string, len(DefaultPackageNames))
	copy(names, DefaultPackageNames)
	return names
}

func (cfg Config) validate() error {
	if cfg.ServerURL == "" {
		return ValidationError{"server_url is required"}
	}
	if cfg.IdentityToken == "" {
		return ValidationError{"identity_token is required"}
	}
	if cfg.PollIntervalSeconds <= 0 {
		return ValidationError{"poll_interval_seconds must be positive"}
	}
	if cfg.MetricsIntervalSeconds <= 0 {
		return ValidationError{"metrics_interval_seconds must be positive"}
	}
	return nil
}

// ValidationError describes invalid configuration values.
type ValidationError struct {
	Message string
}

func (err ValidationError) Error() string {
	return fmt.Sprintf("invalid config: %s", err.Message)
}
