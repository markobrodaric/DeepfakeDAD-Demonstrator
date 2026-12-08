package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestFallbackOnlyOnBackendError(t *testing.T) {
	common := errors.New("pip bootstrap failed")
	if shouldFallbackToCPU("cuda", common) || shouldFallbackToCPU("cuda", nil) || shouldFallbackToCPU("cpu", &backendError{common}) {
		t.Fatal("common or CPU error incorrectly triggered CUDA fallback")
	}
	if !shouldFallbackToCPU("cuda", &backendError{common}) {
		t.Fatal("CUDA-specific error did not trigger fallback")
	}
}

// Exercise the exact installer bootstrap in a clean venv with a real pip wheel.
// Windows runs the native guard. Linux enables only pip's Windows self-modification
// guard, so this also reproduces the reported failure during development.
// Supply a pip 25.1.1 wheel via DFD_TEST_PIP_WHEEL (CI downloads the official wheel).
func TestPipBootstrapRegression(t *testing.T) {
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
		if runtime.GOOS != "windows" {
			for i, v := range c.Env {
				if strings.HasPrefix(v, "PIP_CONFIG_FILE=") {
					c.Env[i] = "PIP_CONFIG_FILE=" + os.DevNull
				}
			}
		}
		b, e := c.CombinedOutput()
		return string(b), e
	}
	if out, e := run(python, "-I", "-m", "venv", "--without-pip", env); e != nil {
		t.Fatal(out, e)
	}
	py := filepath.Join(env, "bin", "python")
	if runtime.GOOS == "windows" {
		py = filepath.Join(env, "Scripts", "python.exe")
	}
	guard := ""
	if runtime.GOOS != "windows" {
		guard = `import sys;sys.path.insert(0,sys.argv[1]);import pip._internal.utils.misc as m;m.WINDOWS=True;sys.path.pop(0);`
	}
	old := `import runpy,sys; p=sys.argv[1];sys.path.insert(0,p);sys.argv=['pip','--disable-pip-version-check','--no-input','install','--no-index','--no-deps',p];runpy.run_module('pip',run_name='__main__')`
	if out, e := run(py, "-I", "-c", guard+old, wheel); e == nil || !strings.Contains(out, "To modify pip, please run the following command") {
		t.Fatalf("old bootstrap did not reproduce the reported failure: %v\n%s", e, out)
	}
	t.Log("Old bootstrap reproduces pip's Windows self-modification error.")
	if out, e := run(py, "-I", "-c", guard+pipBootstrapCode, wheel); e != nil {
		t.Fatal(out, e)
	} else {
		t.Log(out)
	}
	if out, e := run(py, "-I", "-c", pipBootstrapVerify, env); e != nil {
		t.Fatal(out, e)
	} else {
		t.Log(out)
	}
	if out, e := run(py, "-I", "-m", "pip", "--version"); e != nil || !strings.Contains(out, "pip 25.1.1") {
		t.Fatal(out, e)
	}
}
