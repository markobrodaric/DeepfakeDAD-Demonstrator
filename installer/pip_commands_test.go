package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func TestPipInstallArgumentOrder(t *testing.T) {
	want := []string{"-I", "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-cache-dir", "--only-binary=:all:"}
	for name, args := range map[string][]string{
		"CUDA": torchInstallArgs("cuda"), "CPU": torchInstallArgs("cpu"),
		"common": commonInstallArgs(`app with spaces`), "RetinaFace": retinafaceInstallArgs(),
	} {
		if len(args) <= len(want) || !reflect.DeepEqual(args[:len(want)], want) {
			t.Fatalf("%s: wrong pip argument order: %q", name, args)
		}
		if strings.Count(strings.Join(args, " "), "--only-binary=:all:") != 1 {
			t.Fatalf("%s: wheel-only option missing or duplicated", name)
		}
	}
}

// Run the exact production argv through real pip 25.1.1 in a fresh venv.
// First demonstrate the original exit-2 bug, then parse ALL installation
// commands, verify backend-specific options, and execute an offline dry run.
func TestPipInstallCommandsRegression(t *testing.T) {
	wheel := os.Getenv("DFD_TEST_PIP_WHEEL")
	if wheel == "" {
		t.Skip("set DFD_TEST_PIP_WHEEL to a local pip 25.1.1 wheel")
	}
	wheel, err := filepath.Abs(wheel)
	if err != nil {
		t.Fatal(err)
	}
	python := os.Getenv("DFD_TEST_PYTHON")
	if python == "" {
		python, err = exec.LookPath("python")
		if err != nil {
			t.Fatal(err)
		}
	}
	env := filepath.Join(t.TempDir(), "venv")
	run := func(exe string, args ...string) (string, error) {
		c := exec.Command(exe, args...)
		c.Env = isolatedEnv(os.Environ())
		for i, v := range c.Env {
			if strings.HasPrefix(v, "PIP_CONFIG_FILE=") {
				c.Env[i] = "PIP_CONFIG_FILE=" + os.DevNull
			}
		}
		out, e := c.CombinedOutput()
		return string(out), e
	}
	if out, e := run(python, "-I", "-m", "venv", "--without-pip", env); e != nil {
		t.Fatal(out, e)
	}
	py := filepath.Join(env, "bin", "python")
	if filepath.Separator == '\\' {
		py = filepath.Join(env, "Scripts", "python.exe")
	}
	if out, e := run(py, "-I", "-c", pipBootstrapCode, wheel); e != nil {
		t.Fatal(out, e)
	}
	if out, e := run(py, "-I", "-c", pipBootstrapVerify, env); e != nil {
		t.Fatal(out, e)
	}

	old := []string{"-I", "-m", "pip", "--disable-pip-version-check", "--no-input", "--no-cache-dir", "--only-binary=:all:", "install", "--no-deps", "--index-url", "https://download.pytorch.org/whl/cu128", "torch==2.7.1", "torchvision==0.22.1"}
	out, e := run(py, old...)
	var exit *exec.ExitError
	if !errors.As(e, &exit) || exit.ExitCode() != 2 || !strings.Contains(out, "no such option: --only-binary") {
		t.Fatalf("old command did not reproduce report: %v\n%s", e, out)
	}
	if shouldFallbackToCPU("cuda", torchInstallError("cuda", e)) {
		t.Fatal("pip usage error triggered CPU fallback")
	}
	t.Log("Original command reproduced the reported error; CPU fallback correctly rejected.")

	// parse_command handles global options; InstallCommand.parse_args handles
	// install-specific options, exactly as the pip command line does.
	const parseCode = `import sys,json; from pip._internal.cli.main_parser import parse_command; from pip._internal.commands import create_command; cmd,args=parse_command(sys.argv[1:]); assert cmd=='install'; opts,pkgs=create_command(cmd).parse_args(args); assert opts.format_control.only_binary=={':all:'}; print(json.dumps({'index':opts.index_url,'no_deps':opts.ignore_dependencies,'requirements':opts.requirements,'packages':pkgs}))`
	for _, plan := range []struct {
		name string
		args []string
		want []string
	}{
		{"CUDA", torchInstallArgs("cuda"), []string{`"index": "https://download.pytorch.org/whl/cu128"`, `"no_deps": true`, `"torch==2.7.1"`, `"torchvision==0.22.1"`}},
		{"CPU", torchInstallArgs("cpu"), []string{`"index": "https://download.pytorch.org/whl/cpu"`, `"no_deps": true`, `"torch==2.7.1"`, `"torchvision==0.22.1"`}},
		{"common", commonInstallArgs("app with spaces"), []string{`"index": "https://pypi.org/simple"`, `"no_deps": false`, `requirements-hcsi.txt`, `"filelock"`, `"sympy"`}},
		{"RetinaFace", retinafaceInstallArgs(), []string{`"index": "https://pypi.org/simple"`, `"no_deps": true`, `"retinaface-pytorch==0.0.8"`}},
	} {
		out, e := run(py, append([]string{"-I", "-c", parseCode}, plan.args[3:]...)...)
		if e != nil {
			t.Fatalf("%s: %v\n%s", plan.name, e, out)
		}
		for _, w := range plan.want {
			if !strings.Contains(out, w) {
				t.Fatalf("%s missing %s: %s", plan.name, w, out)
			}
		}
		t.Logf("%s: parsed successfully: %s", plan.name, out)
	}
	if out, e := run(py, pipInstallArgs("--dry-run", "--no-index", "--no-deps", "pip==25.1.1")...); e != nil {
		t.Fatal(out, e)
	} else {
		t.Log("Offline pip install dry run passed: " + out)
	}
	if _, e := run(py, "-I", "-c", "raise SystemExit(1)"); !shouldFallbackToCPU("cuda", torchInstallError("cuda", e)) {
		t.Fatal("failed backend package installation should permit fallback")
	}
	if shouldFallbackToCPU("cuda", torchInstallError("cuda", errors.New("could not start Python"))) {
		t.Fatal("process launch failure should not trigger fallback")
	}
}
