// Path: simplectl_agent/internal/metrics/system_info_test.go
// Description: Exercise OS, CPU, memory, and disk helpers for the agent metrics.
package metrics

import (
	"errors"
	"testing"
)

func TestReadOSVersionReturnsPrettyName(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/etc/os-release": {"PRETTY_NAME=\"Ubuntu 24.04\"\n"},
		},
	}
	collector := &SystemCollector{reader: reader}

	value, err := collector.readOSVersion()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != "Ubuntu 24.04" {
		t.Fatalf("expected os version, got %s", value)
	}
}

func TestParseOSReleaseReturnsNameVersion(t *testing.T) {
	value, err := parseOSRelease("NAME=\"Debian\"\nVERSION_ID=\"12\"\n")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != "Debian 12" {
		t.Fatalf("expected Debian 12, got %s", value)
	}
}

func TestParseOSReleaseReturnsNameOnly(t *testing.T) {
	value, err := parseOSRelease("NAME=\"Debian\"\n")

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if value != "Debian" {
		t.Fatalf("expected Debian, got %s", value)
	}
}

func TestParseOSReleaseReturnsErrorOnMissingValues(t *testing.T) {
	_, err := parseOSRelease("ID=debian\n")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadCPUCoresCountsProcessors(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/cpuinfo": {"processor : 0\nprocessor : 1\n"},
		},
	}
	collector := &SystemCollector{reader: reader}

	cores, err := collector.readCPUCores()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if cores != 2 {
		t.Fatalf("expected 2 cores, got %d", cores)
	}
}

func TestReadCPUCoresReturnsErrorOnMissing(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/cpuinfo": {"cpu info\n"},
		},
	}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readCPUCores()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadCPUCoresReturnsErrorOnReadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{},
		errPath:   "/proc/cpuinfo",
	}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readCPUCores()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadOSVersionReturnsErrorOnReadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{},
		errPath:   "/etc/os-release",
	}
	collector := &SystemCollector{reader: reader}

	_, err := collector.readOSVersion()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseDiskStatsAggregatesBytes(t *testing.T) {
	readBytes, writeBytes, err := parseDiskStats(
		"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n",
	)

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if readBytes != 5120 {
		t.Fatalf("expected read bytes 5120, got %d", readBytes)
	}
	if writeBytes != 10240 {
		t.Fatalf("expected write bytes 10240, got %d", writeBytes)
	}
}

func TestParseDiskStatsReturnsErrorOnMissingEntries(t *testing.T) {
	_, _, err := parseDiskStats("invalid\n")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseDiskStatsReturnsErrorOnBadValue(t *testing.T) {
	_, _, err := parseDiskStats("8 0 sda 1 0 bad 0 2 0 20 0 0 0 0 0\n")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestParseDiskStatsReturnsErrorOnBadWriteValue(t *testing.T) {
	_, _, err := parseDiskStats("8 0 sda 1 0 10 0 2 0 bad 0 0 0 0 0\n")

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadDiskIOBytesReturnsErrorOnReadFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{},
		errPath:   "/proc/diskstats",
	}
	collector := &SystemCollector{reader: reader}

	_, _, err := collector.readDiskIOBytes()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestReadMemoryPercentReturnsValue(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/meminfo": {"MemTotal: 2000 kB\nMemAvailable: 1000 kB\n"},
		},
	}
	collector := &SystemCollector{reader: reader}

	percent, err := collector.readMemoryPercent()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if percent != 50 {
		t.Fatalf("expected memory percent 50, got %f", percent)
	}
}

func TestReadMemoryStatsReturnsTotalBytes(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/meminfo": {"MemTotal: 2000 kB\nMemAvailable: 1000 kB\n"},
		},
	}
	collector := &SystemCollector{reader: reader}

	percent, totalBytes, err := collector.readMemoryStats()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if percent != 50 {
		t.Fatalf("expected memory percent 50, got %f", percent)
	}
	if totalBytes != 2048000 {
		t.Fatalf("expected total bytes, got %d", totalBytes)
	}
}

func TestReadDiskUsageReturnsTotals(t *testing.T) {
	collector := &SystemCollector{statfs: &fakeStatfs{total: 2000, free: 500}}

	percent, totalBytes, usedBytes, err := collector.readDiskUsage()

	if err != nil {
		t.Fatalf("expected nil error, got %v", err)
	}
	if percent != 75 {
		t.Fatalf("expected disk percent 75, got %f", percent)
	}
	if totalBytes != 2000 {
		t.Fatalf("expected total bytes, got %d", totalBytes)
	}
	if usedBytes != 1500 {
		t.Fatalf("expected used bytes, got %d", usedBytes)
	}
}

func TestCollectReturnsErrorOnPackageFetcherFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":      {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo":   {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg":   {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo":   {"processor : 0\n"},
			"/etc/os-release": {"PRETTY_NAME=\"Ubuntu 24.04\"\n"},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{
		reader:         reader,
		statfs:         statfs,
		packageFetcher: &fakeVersionFetcher{err: errors.New("packages")},
		packageNames:   []string{"curl"},
	}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnCPUCoresFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":      {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo":   {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg":   {"0.10 0.05 0.01 1/123 456\n"},
			"/etc/os-release": {"PRETTY_NAME=\"Ubuntu 24.04\"\n"},
			"/proc/diskstats": {"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n"},
		},
		errPath: "/proc/cpuinfo",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnOSVersionFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":    {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo": {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg": {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo": {"processor : 0\n"},
			"/proc/diskstats": {
				"8 0 sda 1 0 10 0 2 0 20 0 0 0 0 0\n",
			},
		},
		errPath: "/etc/os-release",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}

func TestCollectReturnsErrorOnDiskIOFailure(t *testing.T) {
	reader := &fakeReader{
		responses: map[string][]string{
			"/proc/stat":      {"cpu 10 0 0 90 0 0 0 0 0 0\n"},
			"/proc/meminfo":   {"MemTotal: 1000 kB\nMemAvailable: 200 kB\n"},
			"/proc/loadavg":   {"0.10 0.05 0.01 1/123 456\n"},
			"/proc/cpuinfo":   {"processor : 0\n"},
			"/etc/os-release": {"PRETTY_NAME=\"Ubuntu 24.04\"\n"},
		},
		errPath: "/proc/diskstats",
	}
	statfs := &fakeStatfs{total: 1000, free: 200}
	collector := &SystemCollector{reader: reader, statfs: statfs}

	_, err := collector.Collect()

	if err == nil {
		t.Fatal("expected error")
	}
}
