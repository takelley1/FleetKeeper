// Path: simplectl_agent/cmd/simplectl-agent/main.go
// Description: Entry point for the Simplectl agent daemon.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"syscall"

	"simplectl-agent/internal/agent"
	"simplectl-agent/internal/config"
)

const defaultConfigPath = "/etc/simplectl/agent.json"

var (
	runFunc                        = run
	exitFunc                       = os.Exit
	dependenciesProvider           = defaultDependencies
	stderrWriter         io.Writer = os.Stderr
)

func main() {
	if err := runFunc(os.Args[1:], nil, dependenciesProvider()); err != nil {
		fmt.Fprintf(stderrWriter, "simplectl-agent error: %s\n", err.Error())
		exitFunc(1)
	}
}

type runner interface {
	Run(context.Context) error
}

type dependencies struct {
	loadConfig    func(string) (config.Config, error)
	buildAgent    func(config.Config) (runner, error)
	notifyContext func() (context.Context, context.CancelFunc)
}

func defaultDependencies() dependencies {
	return dependencies{
		loadConfig:    defaultLoadConfig,
		buildAgent:    defaultBuildAgent,
		notifyContext: defaultNotifyContext,
	}
}

func defaultLoadConfig(path string) (config.Config, error) {
	return config.Load(path)
}

func defaultBuildAgent(cfg config.Config) (runner, error) {
	return agent.NewAgent(cfg, agent.Options{})
}

func defaultNotifyContext() (context.Context, context.CancelFunc) {
	return signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
}

func run(args []string, env map[string]string, deps dependencies) error {
	configPath := resolveConfigPath(env)
	flagSet := flag.NewFlagSet("simplectl-agent", flag.ContinueOnError)
	flagSet.StringVar(&configPath, "config", configPath, "Path to agent config file")
	if err := flagSet.Parse(args); err != nil {
		return err
	}
	cfg, err := deps.loadConfig(configPath)
	if err != nil {
		return err
	}
	runnerInstance, err := deps.buildAgent(cfg)
	if err != nil {
		return err
	}
	if runnerInstance == nil {
		return errors.New("agent not initialized")
	}
	ctx, cancel := deps.notifyContext()
	defer cancel()
	return runnerInstance.Run(ctx)
}

func resolveConfigPath(env map[string]string) string {
	if env != nil {
		if value, ok := env["SIMPLECTL_CONFIG_PATH"]; ok && value != "" {
			return value
		}
	}
	if value := os.Getenv("SIMPLECTL_CONFIG_PATH"); value != "" {
		return value
	}
	return defaultConfigPath
}
