package main

import (
	"archive/tar"
	"archive/zip"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

const version = "0.1.6"
const runtimeURL = "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.11.18%2B20261124-x86_64-pc-windows-msvc-install_only.tar.gz"
const runtimeSHA = "3e4a35e3c238e5090d36bf95c041d9052bc82d6e298cb912ba7f70f6c66cf81a"
const dependencyProfile = "torch-2.7.1-tv-0.22.1-hcsi-v1"

// Match CPython ensurepip: alter_sys=True sets argv[0] to pip/__main__.py
// while pip executes. On Windows, argv[0]="pip" triggers pip's protection
// against overwriting a running pip.exe, even though we are running Python.
const pipBootstrapCode = `import runpy,sys; p=sys.argv[1];sys.path.insert(0,p);sys.argv[1:]=['--disable-pip-version-check','--no-input','install','--no-index','--no-deps',p];runpy.run_module('pip',run_name='__main__',alter_sys=True)`
const pipBootstrapVerify = `import sys,pip;from pathlib import Path;assert sys.prefix!=sys.base_prefix;assert Path(sys.prefix).resolve()==Path(sys.argv[1]).resolve();assert Path(pip.__file__).resolve().is_relative_to(Path(sys.prefix).resolve());assert pip.__version__=='25.1.1';print('pip '+pip.__version__+' ready in private environment')`

// Only a backend-specific failure can justify retrying with CPU. A failed
// Python, pip or common dependency installation must not be hidden by fallback.
type backendError struct{ err error }

func (e *backendError) Error() string { return e.err.Error() }
func (e *backendError) Unwrap() error { return e.err }
func shouldFallbackToCPU(backend string, err error) bool {
	var be *backendError
	return backend == "cuda" && errors.As(err, &be)
}

// All pip install options must appear after the install subcommand. Keep
// command construction in platform-independent code so CI can test the actual
// argv for both backends without downloading multi-gigabyte Torch wheels.
func pipInstallArgs(options ...string) []string {
	return append([]string{"-I", "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-cache-dir", "--only-binary=:all:"}, options...)
}

func torchInstallArgs(backend string) []string {
	index := "https://download.pytorch.org/whl/cpu"
	if backend == "cuda" {
		index = "https://download.pytorch.org/whl/cu128"
	}
	return pipInstallArgs("--no-deps", "--index-url", index, "torch==2.7.1", "torchvision==0.22.1")
}

func commonInstallArgs(app string) []string {
	return pipInstallArgs("--index-url", "https://pypi.org/simple", "-r", filepath.Join(app, "requirements-hcsi.txt"), "filelock", "typing-extensions", "sympy", "networkx", "jinja2", "fsspec", "setuptools")
}

func retinafaceInstallArgs() []string {
	return pipInstallArgs("--no-deps", "--index-url", "https://pypi.org/simple", "retinaface-pytorch==0.0.8")
}

// A pip usage error (exit 2), failure to start Python, or cancellation is not
// evidence of a CUDA problem. Only a failed backend package install (exit 1)
// should trigger a CPU retry here. The runtime self-test has its own policy.
func torchInstallError(backend string, err error) error {
	if err == nil {
		return nil
	}
	wrapped := fmt.Errorf("%s PyTorch installation failed: %w", backend, err)
	var exit *exec.ExitError
	if errors.As(err, &exit) && exit.ExitCode() == 1 {
		return &backendError{wrapped}
	}
	return wrapped
}

type installation struct {
	Version         string `json:"version"`
	Profile         string `json:"profile"`
	AppDir          string `json:"app_dir"`
	EnvDir          string `json:"env_dir"`
	Device          string `json:"device"`
	GPU             string `json:"gpu,omitempty"`
	ShortcutWarning bool   `json:"shortcut_warning,omitempty"`
}

// Archive extraction is constrained to its own newly created directory.
func safePath(root, name string) (string, error) {
	name = strings.ReplaceAll(name, "\\", "/")
	if name == "" || strings.HasPrefix(name, "/") || strings.Contains(name, ":") {
		return "", fmt.Errorf("invalid archive path: %q", name)
	}
	for _, part := range strings.Split(name, "/") {
		if part == ".." {
			return "", fmt.Errorf("invalid archive path: %q", name)
		}
	}
	out := filepath.Join(root, filepath.FromSlash(name))
	if !inside(root, out) && filepath.Clean(out) != filepath.Clean(root) {
		return "", fmt.Errorf("archive path escapes root")
	}
	return out, nil
}
func inside(root, target string) bool {
	rel, err := filepath.Rel(root, target)
	return err == nil && rel != "." && rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator)) && !filepath.IsAbs(rel)
}
func writeFileFrom(dst string, r io.Reader, mode os.FileMode) error {
	if err := os.MkdirAll(filepath.Dir(dst), 0755); err != nil {
		return err
	}
	f, err := os.OpenFile(dst, os.O_CREATE|os.O_EXCL|os.O_WRONLY, mode)
	if err != nil {
		return err
	}
	_, err = io.Copy(f, r)
	c := f.Close()
	if err != nil {
		return err
	}
	return c
}
func unzipPayload(blob []byte, root string) error {
	zr, err := zip.NewReader(bytes.NewReader(blob), int64(len(blob)))
	if err != nil {
		return err
	}
	for _, f := range zr.File {
		dst, err := safePath(root, f.Name)
		if err != nil {
			return err
		}
		if f.FileInfo().IsDir() {
			if err = os.MkdirAll(dst, 0755); err != nil {
				return err
			}
			continue
		}
		if !f.Mode().IsRegular() {
			return fmt.Errorf("unsupported zip entry %s", f.Name)
		}
		r, err := f.Open()
		if err != nil {
			return err
		}
		err = writeFileFrom(dst, r, 0644)
		r.Close()
		if err != nil {
			return err
		}
	}
	return nil
}
func untarRuntime(archive, root string) error {
	f, err := os.Open(archive)
	if err != nil {
		return err
	}
	defer f.Close()
	gz, err := gzip.NewReader(f)
	if err != nil {
		return err
	}
	defer gz.Close()
	tr := tar.NewReader(gz)
	for {
		h, err := tr.Next()
		if err == io.EOF {
			return nil
		}
		if err != nil {
			return err
		}
		dst, err := safePath(root, h.Name)
		if err != nil {
			return err
		}
		switch h.Typeflag {
		case tar.TypeDir:
			err = os.MkdirAll(dst, 0755)
		case tar.TypeReg, tar.TypeRegA:
			err = writeFileFrom(dst, tr, 0644)
		default:
			return fmt.Errorf("unsupported runtime archive entry: %s (%d)", h.Name, h.Typeflag)
		}
		if err != nil {
			return err
		}
	}
}
func hashFile(path string) (string, error) {
	f, e := os.Open(path)
	if e != nil {
		return "", e
	}
	defer f.Close()
	h := sha256.New()
	_, e = io.Copy(h, f)
	return hex.EncodeToString(h.Sum(nil)), e
}
func statePath(program string) string { return filepath.Join(program, "installation.json") }
func readState(program string) (installation, error) {
	var s installation
	b, e := os.ReadFile(statePath(program))
	if e != nil {
		return s, e
	}
	e = json.Unmarshal(b, &s)
	if e != nil {
		return s, e
	}
	if !inside(filepath.Join(program, "apps"), s.AppDir) || !inside(filepath.Join(program, "environments"), s.EnvDir) || (s.Device != "cpu" && s.Device != "cuda") {
		return s, fmt.Errorf("invalid installation paths")
	}
	return s, nil
}
func writeState(program string, s installation) error {
	b, e := json.MarshalIndent(s, "", "  ")
	if e != nil {
		return e
	}
	tmp, e := os.CreateTemp(program, "state-")
	if e != nil {
		return e
	}
	name := tmp.Name()
	defer os.Remove(name)
	_, e = tmp.Write(b)
	c := tmp.Close()
	if e != nil {
		return e
	}
	if c != nil {
		return c
	}
	return os.Rename(name, statePath(program))
}

// Filter variables which could cause a child Python/pip to write outside its venv.
func isolatedEnv(env []string) []string {
	out := []string{}
	for _, v := range env {
		k, _, _ := strings.Cut(v, "=")
		k = strings.ToUpper(k)
		if strings.HasPrefix(k, "PYTHON") || strings.HasPrefix(k, "PIP_") || strings.HasPrefix(k, "CONDA") || k == "VIRTUAL_ENV" || k == "TCL_LIBRARY" || k == "TK_LIBRARY" || k == "CUDA_VISIBLE_DEVICES" {
			continue
		}
		out = append(out, v)
	}
	return append(out, "PIP_CONFIG_FILE=NUL", "PYTHONNOUSERSITE=1", "PIP_DISABLE_PIP_VERSION_CHECK=1", "PIP_NO_INPUT=1")
}
