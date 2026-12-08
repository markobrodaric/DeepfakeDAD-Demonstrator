package main

import (
	"archive/zip"
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSafePath(t *testing.T) {
	r := t.TempDir()
	for _, p := range []string{"../escape", "a/../../escape", "/absolute", "C:\\bad", "a\\..\\b"} {
		if _, e := safePath(r, p); e == nil {
			t.Errorf("accepted %s", p)
		}
	}
	if p, e := safePath(r, "python/Lib/file.py"); e != nil || !inside(r, p) {
		t.Fatal(p, e)
	}
}
func TestPayload(t *testing.T) {
	var b bytes.Buffer
	z := zip.NewWriter(&b)
	f, _ := z.Create("main.py")
	f.Write([]byte("ok"))
	z.Close()
	r := t.TempDir()
	if e := unzipPayload(b.Bytes(), r); e != nil {
		t.Fatal(e)
	}
	data, e := os.ReadFile(filepath.Join(r, "main.py"))
	if e != nil || string(data) != "ok" {
		t.Fatal(e)
	}
}
func TestIsolation(t *testing.T) {
	env := strings.Join(isolatedEnv([]string{"Path=abc", "PYTHONPATH=evil", "Pip_Target=elsewhere", "CONDA_PREFIX=old", "VIRTUAL_ENV=old", "PIP_INDEX_URL=other", "CUDA_VISIBLE_DEVICES=-1"}), "\n")
	for _, s := range []string{"evil", "elsewhere", "old", "other", "DEVICES"} {
		if strings.Contains(env, s) {
			t.Fatal(env)
		}
	}
	if !strings.Contains(env, "Path=abc") || !strings.Contains(env, "PIP_CONFIG_FILE=NUL") {
		t.Fatal(env)
	}
}
func TestState(t *testing.T) {
	r := t.TempDir()
	s := installation{Version: version, Profile: dependencyProfile, AppDir: filepath.Join(r, "apps", "one"), EnvDir: filepath.Join(r, "environments", "one"), Device: "cpu"}
	if e := writeState(r, s); e != nil {
		t.Fatal(e)
	}
	if v, e := readState(r); e != nil || v != s {
		t.Fatal(v, e)
	}
	s.AppDir = filepath.Join(r, "wrong")
	if e := writeState(r, s); e != nil {
		t.Fatal(e)
	}
	if _, e := readState(r); e == nil {
		t.Fatal("accepted foreign path")
	}
}
